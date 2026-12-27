// Hindi voices misread Hindi written in English letters, so the usual words are respelled.
// English words stay as they are, because Hindi voices read those well.
const WORDS = `
aa आ|aaj आज|aap आप|aapka आपका|aapke आपके|aapki आपकी|aapko आपको|aapne आपने|aata आता|aati आती|aate आते
aayega आएगा|aayegi आएगी|ab अब|abhi अभी|accha अच्छा|acha अच्छा|achha अच्छा|acchi अच्छी|achi अच्छी|achhi अच्छी|acche अच्छे|ache अच्छे|achhe अच्छे
adhoora अधूरा|adhura अधूरा|agar अगर|agla अगला|agle अगले|alag अलग|andar अंदर|apna अपना|apne अपने|apni अपनी
arre अरे|are अरे|aur और|aaya आया|aaye आए|baad बाद|baaki बाकी|baki बाकी|bada बड़ा|badi बड़ी|bade बड़े|badal बदल|badhiya बढ़िया|badiya बढ़िया
bahut बहुत|bahot बहुत|baje बजे|baj बज|banta बनता|banega बनेगा|bas बस|bata बता|batao बताओ|bataiye बताइए|batayein बताएं|bataye बताए|batayiye बताइए
bhai भाई|bhej भेज|bhejo भेजो|bheja भेजा|bhi भी|bhookh भूख|bhook भूख|bina बिना|bilkul बिल्कुल|bola बोला|bolo बोलो|boliye बोलिए|bolein बोलें
chahiye चाहिए|chahie चाहिए|chahte चाहते|chahta चाहता|chahti चाहती|chahenge चाहेंगे|chahein चाहें|chalega चलेगा|chalo चलो|chaliye चलिए
chuka चुका|chuki चुकी|chuke चुके|chuna चुना|chunein चुनें|chuniye चुनिए|chota छोटा|chhota छोटा|chhoti छोटी
dal डाल|daal डाल|dala डाला|dekh देख|dekha देखा|dekhiye देखिए|dekhna देखना|dekho देखो|dega देगा|dein दें|den दें|dena देना|denge देंगे|deta देता|deti देती|dete देते
dhang ढंग|dhoond ढूंढ|dhoondh ढूंढ|dhund ढूंढ|dhundh ढूंढ|dijiye दीजिए|dikha दिखा|dikhao दिखाओ|dikhaun दिखाऊं|dikhaoon दिखाऊं|din दिन|diya दिया|diye दिए|di दी|do दो|dono दोनों|doosra दूसरा|dusra दूसरा|doosre दूसरे|dusre दूसरे|doosri दूसरी|dusri दूसरी
doon दूं|dun दूं|du दूं|ek एक|gaya गया|gaye गए|gayi गई|gai गई|ghar घर|ghante घंटे|garam गरम|garma गरमा
haan हां|han हां|haa हां|hai है|hain हैं|halka हल्का|halki हल्की|halke हल्के|hamare हमारे|hamara हमारा|hamari हमारी|har हर|ho हो|hoga होगा|hogi होगी|honge होंगे|hota होता|hoti होती|hote होते|hone होने|hona होना|hu हूं|hun हूं|hoon हूं|hua हुआ|hui हुई|hue हुए|hum हम|humne हमने
inme इनमें|inmein इनमें|inka इनका|inki इनकी|inke इनके|isme इसमें|ismein इसमें|is इस|isse इससे|iska इसका|iske इसके|iski इसकी|isko इसको|ise इसे|isliye इसलिए|itna इतना|itne इतने|itni इतनी
jaayega जाएगा|jayega जाएगा|jayegi जाएगी|jaldi जल्दी|jaisa जैसा|jaise जैसे|jaisi जैसी|jab जब|ja जा|jaa जा|jaata जाता|jata जाता|jati जाती|jo जो|ji जी|jitna जितना|jyada ज्यादा|zyada ज्यादा
ka का|kaafi काफी|kafi काफी|kaam काम|kab कब|kabhi कभी|kaha कहा|kahan कहां|kaisa कैसा|kaise कैसे|kaisi कैसी|kam कम|kar कर|kara करा|karo करो|kardo कर दो|kardoon कर दूं|kardun कर दूं|karein करें|karen करें|karna करना|karne करने|karni करनी|karke करके|karunga करूंगा|karungi करूंगी|karun करूं|karoon करूं|karu करूं|karta करता|karte करते|karti करती|kare करे|karenge करेंगे|karega करेगा|kariye करिए
kaun कौन|kaunsa कौन सा|kaunsi कौन सी|kaunse कौन से|konsa कौन सा|ke के|ki की|ko को|koi कोई|kitna कितना|kitne कितने|kitni कितनी|kiya किया|kiye किए|kis किस|kisi किसी|kijiye कीजिए|kripya कृपया|kul कुल|kuch कुछ|kuchh कुछ|kya क्या|kyunki क्योंकि|kyonki क्योंकि|kyun क्यों|kyon क्यों
khana खाना|khaana खाना|khane खाने|khaane खाने|khate खाते|khaate खाते|khaiye खाइए|khush खुश
lagbhag लगभग|laga लगा|lagega लगेगा|lagenge लगेंगे|lagta लगता|lagte लगते|lagti लगती|lagi लगी|lage लगे|lekin लेकिन|le ले|lein लें|len लें|lena लेना|lijiye लीजिए|liya लिया|liye लिए|li ली|lo लो
madad मदद|maaf माफ|mangwa मंगवा|mangwao मंगवाओ|mangwana मंगवाना|mangwani मंगवानी|mangao मंगाओ|mast मस्त|matlab मतलब|mat मत|mazedaar मजेदार|mazedar मजेदार|main मैं|mai मैं|maine मैंने|mein में|me में|mera मेरा|mere मेरे|meri मेरी|mila मिला|mile मिले|mili मिली|milega मिलेगा|milegi मिलेगी|milenge मिलेंगे|mil मिल|milta मिलता|milte मिलते|mirchi मिर्ची|mujhe मुझे|mujhse मुझसे
na ना|naam नाम|naya नया|naye नए|nayi नई|ne ने|neeche नीचे|nahi नहीं|nahin नहीं|nai नहीं|namaste नमस्ते
paas पास|pas पास|paise पैसे|par पर|pe पे|pasand पसंद|pata पता|pate पते|pehla पहला|pehle पहले|pehli पहली|phir फिर|fir फिर|poora पूरा|pura पूरा|poura पूरा|poori पूरी|puri पूरी
raha रहा|rahe रहे|rahi रही|reh रह|rakha रखा|rakhe रखे|rakhi रखी|rakh रख|raat रात|rupaye रुपये|rupay रुपये|ruko रुको
saath साथ|sath साथ|sab सब|sabhi सभी|sabse सबसे|sahi सही|sakta सकता|sakte सकते|sakti सकती|sake सके|sakein सकें|sasta सस्ता|saste सस्ते|sasti सस्ती|se से|shaam शाम|shayad शायद|shukriya शुक्रिया|dhanyavaad धन्यवाद|dhanyavad धन्यवाद|sirf सिर्फ|subah सुबह|swaad स्वाद|swadisht स्वादिष्ट|suno सुनो|suniye सुनिए
taaki ताकि|taki ताकि|tak तक|tarah तरह|taiyar तैयार|teekha तीखा|tikha तीखा|teekhi तीखी|teekhe तीखे|teen तीन|theek ठीक|thik ठीक|thoda थोड़ा|thodi थोड़ी|thode थोड़े|tha था|thi थी|to तो|toh तो|tum तुम
udhar उधर|unka उनका|unke उनके|unme उनमें|unmein उनमें|upar ऊपर|us उस|uska उसका|uske उसके|uski उसकी|usko उसको|use उसे|usme उसमें|usmein उसमें
vaala वाला|wala वाला|waala वाला|wale वाले|waale वाले|wali वाली|waali वाली|wahi वही|wahin वहीं|wahan वहां|wo वो|woh वो|vo वो|waqt वक्त|ya या|yaar यार|yahi यही|yahan यहां|yeh ये|ye ये|yani यानी
zaroor ज़रूर|jaroor ज़रूर|zarur ज़रूर|zaroorat ज़रूरत
`;

const HINDI = new Map(
  WORDS.split(/[|\n]/)
    .filter(Boolean)
    .map((pair) => {
      const space = pair.indexOf(" ");
      return [pair.slice(0, space), pair.slice(space + 1)] as const;
    }),
);

// These are English words or dish names too, so alone they don't make a sentence Hinglish.
const ALSO_ENGLISH = new Set(
  "are ache bas dal den di din do du fir ha ho hum hue is ja ji ka ki le li lo main mat me mere mile na ne pas pate pe puri par reh sake se teen tha to us use ya ye".split(" "),
);
// Dishes that share a spelling with one of the words above.
const DISHES = /\b(dal (?:makhani|tadka|fry)|(?:pani|bhel|sev) puri|lemon rice)\b/gi;

const count = (text: string) =>
  (text.toLowerCase().match(/[a-z]+/g) ?? []).filter(
    (word) => HINDI.has(word) && !ALSO_ENGLISH.has(word),
  ).length;

export const isHinglish = (text: string) => count(text) >= 2;

/** "Kaunsa add karun?" becomes "कौन सा add करूं?" */
export function toHindi(sentence: string) {
  if (!count(sentence)) return sentence;
  return sentence
    .split(DISHES)
    .map((part, index) =>
      index % 2 ? part : part.replace(/[a-z]+/gi, (word) => HINDI.get(word.toLowerCase()) ?? word),
    )
    .join("");
}
