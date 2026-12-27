import { isHinglish, toHindi } from "./hinglish";

// Browsers build this in, but TypeScript doesn't describe it, and Chrome uses a prefix.
type Recognition = {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  start: () => void;
  stop: () => void;
  abort: () => void;
  onresult: (event: { results: ArrayLike<{ isFinal: boolean; 0: { transcript: string } }> }) => void;
  onerror: (event: { error: string }) => void;
  onend: () => void;
};
const browser = window as unknown as Record<string, (new () => Recognition) | undefined>;
const SpeechRecognition = browser.SpeechRecognition ?? browser.webkitSpeechRecognition;

export const canListen = !!SpeechRecognition;

const FIRST_WORD_MS = 9000;
const PAUSE_MS = 2200;
// The browser is still working out the last word.
const UNSURE_PAUSE_MS = 5000;
const LONGEST_MS = 60000;
// The start of a sentence, or a sound made while thinking.
const UNFINISHED =
  /^(a|an|the|and|um+|uh+|h?mm+|i|i'd|i'm|i am|i want|i want to|i need|i would|i would like|i'd like|i would like to|i'd like to|can|can you|please|get|get me|order|mujhe|mujhko|main|mai|mera|ek)$/i;

// Anything else this short is probably a word that got cut off, such as "Bir" for "Biryani".
const SHORT_WORDS =
  /^(yes|yep|yup|no|ok|haa?n|ha|ji|na|nah|one|two|six|ten|ek|do|teen|egg|veg|dal|pav|hi|hey|aur|bas|\d+)$/i;

function isUnfinished(text: string) {
  const words = text.replace(/[.,…?!]+$/, "").trim();
  return UNFINISHED.test(words) || (/^[a-z\d]{1,3}$/i.test(words) && !SHORT_WORDS.test(words));
}

/** Joins the phrases. Some browsers repeat the earlier words, or half a word, in each new one. */
function join(phrases: string[]) {
  const kept: string[] = [];
  for (const phrase of phrases.map((text) => text.trim()).filter(Boolean)) {
    const last = kept.at(-1)?.toLowerCase();
    const next = phrase.toLowerCase();
    if (last && (`${next} `.startsWith(`${last} `) || (last.length > 2 && next.startsWith(last)))) {
      kept.pop();
    }
    kept.push(phrase);
  }
  return kept.join(" ");
}

export type Listening = {
  /** Everything that was said, once the speaker stops. Fails with "unsure" if it may be cut off. */
  heard: Promise<string>;
  finish: () => void;
  cancel: () => void;
};

export function listen(onWords: (soFar: string) => void): Listening {
  stopSpeaking();
  let settle = (_: string) => {};
  let fail = (_: string) => {};
  const heard = new Promise<string>((resolve, reject) => {
    settle = resolve;
    fail = reject;
  });

  let earlier = "";
  let words = "";
  let sure = true;
  let finishing = false;
  let settled = false;
  let recognition: Recognition;

  function end(problem?: string) {
    if (settled) return;
    settled = true;
    clearTimeout(pause);
    clearTimeout(longest);
    recognition.abort();
    if (problem) fail(problem);
    else if (words && (!sure || isUnfinished(words))) fail("unsure");
    else settle(words);
  }

  function finish() {
    if (finishing) return;
    finishing = true;
    clearTimeout(pause);
    recognition.stop();
    // The last words can still arrive after stopping.
    setTimeout(end, 3000);
  }

  function start() {
    recognition = new SpeechRecognition!();
    recognition.lang = "en-IN";
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.onresult = ({ results }) => {
      if (settled) return;
      const latest = join([earlier, ...Array.from(results, (result) => result[0].transcript)]);
      const nowSure = Array.from(results).every((result) => result.isFinal);
      if (latest === words && nowSure === sure) return;
      words = latest;
      sure = nowSure;
      onWords(words);
      if (finishing) return;
      clearTimeout(pause);
      pause = setTimeout(finish, !sure || isUnfinished(words) ? UNSURE_PAUSE_MS : PAUSE_MS);
    };
    recognition.onerror = ({ error }) => {
      if (error !== "no-speech" && error !== "aborted") end(error);
    };
    // Chrome sometimes stops by itself in the middle, so carry on from there.
    recognition.onend = () => {
      if (settled) return;
      if (finishing) return end();
      earlier = words;
      setTimeout(() => {
        if (settled) return;
        if (finishing) end();
        else start();
      }, 150);
    };
    try {
      recognition.start();
    } catch {
      end("not-started");
    }
  }

  let pause = setTimeout(finish, FIRST_WORD_MS);
  const longest = setTimeout(finish, LONGEST_MS);
  start();
  return {
    heard,
    finish,
    cancel: () => {
      words = "";
      end();
    },
  };
}

const LONGEST_SPOKEN = 260;
const ONES =
  "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(
    " ",
  );
const TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split(" ");

function inWords(number: number): string {
  const rest = (size: number) => (number % size ? ` ${inWords(number % size)}` : "");
  if (number < 20) return ONES[number];
  if (number < 100) return TENS[Math.floor(number / 10) - 2] + rest(10);
  if (number < 1000) return `${ONES[Math.floor(number / 100)]} hundred${rest(100)}`;
  if (number < 100000) return `${inWords(Math.floor(number / 1000))} thousand${rest(1000)}`;
  return String(number);
}

/** A Hindi voice reads digits in Hindi, so an English sentence needs them in words. */
function sayNumbers(sentence: string) {
  const plain = sentence.replace(/(\d),(?=\d)/g, "$1");
  if (/[\u0900-\u097F]/.test(sentence)) return plain.replace(/₹\s?(\d+)/g, "$1 रुपये");
  return plain
    .replace(/₹\s?(\d+)/g, "$1 rupees")
    .replace(/(\d+):00\b/g, "$1")
    .replace(/(\d+):(\d\d)/g, "$1 $2")
    .replace(/(\d+)\.(\d)\b/g, "$1 point $2")
    .replace(/\d+/g, (digits) => inWords(Number(digits)));
}

/** Reads well aloud: no symbols, and no long lists. */
export function forSpeech(text: string) {
  const hinglish = isHinglish(text);
  const sentences = text
    .replace(/\((regular|large|small|medium|half|full)\)/gi, "")
    .replace(/^\s*(?:[-*•]|\d+\.)\s+/gm, "")
    .replace(/[*_`#★]|\p{Extended_Pictographic}|\uFE0F/gu, "")
    .replace(/([^.!?।,:;\s])[ \t]*\n+/g, "$1. ")
    .replace(/\s+/g, " ")
    .replace(/ ([,.:!?])/g, "$1")
    .trim()
    .split(/(?<=[.!?।])\s+/)
    .filter((sentence) => /[\p{L}\p{N}]/u.test(sentence));

  const short: string[] = [];
  let length = 0;
  for (const sentence of sentences) {
    if (short.length && length + sentence.length > LONGEST_SPOKEN) break;
    short.push(sentence);
    length += sentence.length;
  }
  // A question at the end is what Genie is waiting for.
  const last = sentences.at(-1);
  if (last?.endsWith("?") && short.length < sentences.length) short.push(last);
  return short.map((sentence) => sayNumbers(hinglish ? toHindi(sentence) : sentence));
}

/** The most natural voice on this device for the language of the text. */
export function pickVoice(voices: SpeechSynthesisVoice[], text: string) {
  const hindi = isHinglish(text) || /[\u0900-\u097F]/.test(text);
  function score({ name, lang }: SpeechSynthesisVoice) {
    const language = lang.replace("_", "-").toLowerCase();
    const isHindi = language.startsWith("hi");
    if (!isHindi && (hindi || !language.startsWith("en"))) return 0;
    const quality = /natural|neural|premium|enhanced|siri/i.test(name) ? 3 : /google/i.test(name) ? 2 : 1;
    const accent = language === "en-in" ? 3 : isHindi ? 2 : 1;
    return quality * 2 + accent;
  }
  return voices.filter(score).sort((a, b) => score(b) - score(a))[0];
}

/** The list is empty until the browser has loaded it. */
function loadVoices(): Promise<SpeechSynthesisVoice[]> {
  const speech = window.speechSynthesis;
  if (speech.getVoices().length) return Promise.resolve(speech.getVoices());
  return new Promise((resolve) => {
    const done = () => resolve(speech.getVoices());
    speech.addEventListener("voiceschanged", done, { once: true });
    setTimeout(done, 1500);
  });
}

let latestSpeech = 0;

export function stopSpeaking() {
  latestSpeech += 1;
  window.speechSynthesis?.cancel();
}

export async function speak(text: string) {
  if (!window.speechSynthesis) return;
  stopSpeaking();
  const mine = latestSpeech;
  const voice = pickVoice(await loadVoices(), text);
  if (mine !== latestSpeech) return;
  const inHindi = isHinglish(text) || /[\u0900-\u097F]/.test(text);
  // Without a Hindi voice, Hindi comes out as gibberish.
  const sentences = inHindi && !voice ? ["The answer is on your screen."] : forSpeech(text);
  // One sentence at a time, because Chrome cuts off a long one.
  for (const sentence of sentences) {
    const speech = new SpeechSynthesisUtterance(sentence);
    if (voice) speech.voice = voice;
    speech.lang = voice?.lang ?? "en-IN";
    window.speechSynthesis.speak(speech);
  }
}
