import hashlib
import secrets
from datetime import timedelta
from typing import Annotated, Self
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, BeforeValidator, Field, StringConstraints, model_validator

from backend import db
from backend.catalog import CITY_CENTRES, City, Location, distance_km, parse_city
from backend.errors import RequestError
from backend.rules import Allergen, Diet, parse_allergens, parse_diet

SESSION_LIFETIME = timedelta(days=30)
TEST_TOKEN_LIFETIME = timedelta(days=7)
MAX_KM_FROM_CENTRE = 40
MAX_FAILED_LOGINS = 20
FAILED_LOGIN_WINDOW = timedelta(minutes=10)

hasher = PasswordHasher()
# Checked when the email is unknown, so both kinds of failed login take the same time.
UNUSED_HASH = hasher.hash(secrets.token_urlsafe())

Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    ),
]


class Profile(BaseModel):
    diet: Annotated[Diet, BeforeValidator(parse_diet)]
    allergens: Annotated[list[Allergen], BeforeValidator(parse_allergens)] = []
    city: Annotated[City, BeforeValidator(parse_city)]
    budget: int | None = Field(None, ge=1, description="Usual budget for one order, in rupees")
    address: str = Field("", max_length=300)
    lat: float | None = None
    lng: float | None = None

    @model_validator(mode="after")
    def fill_in_the_location(self) -> Self:
        centre = CITY_CENTRES[self.city]
        if self.lat is None or self.lng is None:
            self.lat, self.lng = centre.lat, centre.lng
        elif distance_km(Location(lat=self.lat, lng=self.lng), centre) > MAX_KM_FROM_CENTRE:
            raise ValueError(f"That location is too far from {self.city}.")
        self.address = self.address.strip() or f"{self.city} city centre"
        return self


class Credentials(BaseModel):
    email: Email
    password: str = Field(min_length=8, max_length=128)


class SignUp(Credentials):
    profile: Profile


class User(BaseModel):
    id: UUID
    email: str | None
    diet: Diet
    allergens: list[Allergen]
    city: City
    address: str
    lat: float
    lng: float
    budget: int | None

    @property
    def location(self) -> Location:
        return Location(lat=self.lat, lng=self.lng)


USER_COLUMNS = "id, email, diet, allergens, city, address, lat, lng, budget"


def create_user(
    profile: Profile, email: str | None = None, password_hash: str | None = None
) -> User:
    with db.pool().connection() as connection:
        row = connection.execute(
            f"""
            INSERT INTO users
                (email, password_hash, diet, allergens, city, address, lat, lng, budget)
            VALUES
                (%(email)s, %(password_hash)s, %(diet)s, %(allergens)s, %(city)s, %(address)s,
                 %(lat)s, %(lng)s, %(budget)s)
            RETURNING {USER_COLUMNS}
            """,
            {**profile.model_dump(mode="json"), "email": email, "password_hash": password_hash},
        ).fetchone()
    return User(**row)


def sign_up(details: SignUp) -> User:
    try:
        return create_user(details.profile, details.email, hasher.hash(details.password))
    except UniqueViolation as error:
        raise RequestError("There is already an account with that email. Log in instead.") from error


def log_in(credentials: Credentials, address: str) -> User:
    with db.pool().connection() as connection:
        connection.execute(
            "DELETE FROM failed_logins WHERE failed_at < now() - %s", (FAILED_LOGIN_WINDOW,)
        )
        failed = connection.execute(
            "SELECT count(*) AS times FROM failed_logins WHERE email = %s AND address = %s",
            (credentials.email, address),
        ).fetchone()
        if failed["times"] >= MAX_FAILED_LOGINS:
            raise RequestError("Too many failed logins. Try again in 10 minutes.", 429)
        row = connection.execute(
            f"SELECT {USER_COLUMNS}, password_hash FROM users WHERE email = %s",
            (credentials.email,),
        ).fetchone()
    try:
        hasher.verify(row["password_hash"] if row else UNUSED_HASH, credentials.password)
    except VerifyMismatchError:
        row = None
    if row is None:
        with db.pool().connection() as connection:
            connection.execute(
                "INSERT INTO failed_logins (email, address) VALUES (%s, %s)",
                (credentials.email, address),
            )
        raise RequestError("The email or password is wrong.", 401)
    return User(**row)


def update_profile(user_id: UUID, profile: Profile) -> User:
    with db.pool().connection() as connection:
        row = connection.execute(
            f"""
            UPDATE users
            SET diet = %(diet)s, allergens = %(allergens)s, city = %(city)s, budget = %(budget)s,
                address = %(address)s, lat = %(lat)s, lng = %(lng)s
            WHERE id = %(id)s
            RETURNING {USER_COLUMNS}
            """,
            {**profile.model_dump(mode="json"), "id": user_id},
        ).fetchone()
    return User(**row)


def _hash_token(token: str) -> str:
    # Tokens are long and random, so a fast hash is enough.
    return hashlib.sha256(token.encode()).hexdigest()


def create_token(user_id: UUID, lifetime: timedelta = SESSION_LIFETIME) -> str:
    token = f"twiggy_{secrets.token_urlsafe(32)}"
    with db.pool().connection() as connection:
        connection.execute(
            "INSERT INTO tokens (token_hash, user_id, expires_at) VALUES (%s, %s, now() + %s)",
            (_hash_token(token), user_id, lifetime),
        )
    return token


def delete_token(token: str) -> None:
    with db.pool().connection() as connection:
        connection.execute("DELETE FROM tokens WHERE token_hash = %s", (_hash_token(token),))


def user_for_token(token: str) -> User | None:
    columns = ", ".join(f"users.{name}" for name in USER_COLUMNS.split(", "))
    with db.pool().connection() as connection:
        row = connection.execute(
            f"""
            SELECT {columns} FROM tokens JOIN users ON users.id = tokens.user_id
            WHERE tokens.token_hash = %s AND tokens.expires_at > now()
            """,
            (_hash_token(token),),
        ).fetchone()
    return User(**row) if row else None
