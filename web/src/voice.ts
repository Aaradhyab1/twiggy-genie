// Browsers build this in, but TypeScript doesn't describe it, and Chrome uses a prefix.
type Recognition = {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  start: () => void;
  stop: () => void;
  abort: () => void;
  onresult: (event: { results: ArrayLike<{ 0: { transcript: string } }> }) => void;
  onerror: (event: { error: string }) => void;
  onend: () => void;
};
const browser = window as unknown as Record<string, (new () => Recognition) | undefined>;
const SpeechRecognition = browser.SpeechRecognition ?? browser.webkitSpeechRecognition;

export const canListen = !!SpeechRecognition;

const FIRST_WORD_MS = 9000;
const PAUSE_MS = 2200;
const LONGEST_MS = 60000;
// The start of a sentence, or a sound made while thinking.
const UNFINISHED =
  /^(a|an|the|and|um+|uh+|h?mm+|i|i'd|i'm|i am|i want|i want to|i need|i would|i would like|i'd like|i would like to|i'd like to|can|can you|please|get|get me|order|mujhe|mujhko|main|mai|mera|ek)$/i;

export const isUnfinished = (text: string) => UNFINISHED.test(text.replace(/[.,…]+$/, "").trim());

/** Joins the phrases. Chrome on Android repeats the earlier words in each new one. */
function join(phrases: string[]) {
  const kept: string[] = [];
  for (const phrase of phrases.map((text) => text.trim()).filter(Boolean)) {
    const last = kept.at(-1)?.toLowerCase();
    if (last && `${phrase.toLowerCase()} `.startsWith(`${last} `)) kept.pop();
    kept.push(phrase);
  }
  return kept.join(" ");
}

export type Listening = {
  /** Everything that was said, once the speaker stops. Empty after a silence. */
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
    else settle(words);
  }

  function finish() {
    if (finishing) return;
    finishing = true;
    clearTimeout(pause);
    recognition.stop();
    // The last words can still arrive after stopping.
    setTimeout(end, 1000);
  }

  function start() {
    recognition = new SpeechRecognition!();
    recognition.lang = "en-IN";
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.onresult = ({ results }) => {
      if (settled) return;
      const latest = join([earlier, ...Array.from(results, (result) => result[0].transcript)]);
      if (latest === words) return;
      words = latest;
      onWords(words);
      if (finishing) return;
      clearTimeout(pause);
      pause = setTimeout(finish, isUnfinished(words) ? PAUSE_MS * 2 : PAUSE_MS);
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
const HINGLISH =
  /\b(aap|aapka|aapke|aapki|aur|hai|hain|haan|nahi|nahin|kya|kaunsa|kuch|karun|karoon|karna|kar|dun|doon|chahiye|chahte|mein|mera|liye|wala|wali|yeh|ye|bhi|sirf|theek|thik|ke|ki|ka|ko|se|raha|gaya|gayi)\b/gi;

/** Reads well aloud: no symbols, and no long lists. */
export function forSpeech(text: string) {
  const inHindi = /[\u0900-\u097F]/.test(text);
  const sentences = text
    .replace(/₹\s?([\d,]+)/g, (_, amount: string) => `${amount.replaceAll(",", "")} ${inHindi ? "रुपये" : "rupees"}`)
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
  return short;
}

/** The most natural voice on this device for the language of the text. */
export function pickVoice(voices: SpeechSynthesisVoice[], text: string) {
  const hindi = /[\u0900-\u097F]/.test(text);
  const hinglish = (text.match(HINGLISH)?.length ?? 0) >= 2;
  function score({ name, lang }: SpeechSynthesisVoice) {
    const language = lang.replace("_", "-").toLowerCase();
    const isHindi = language.startsWith("hi");
    if (!isHindi && (hindi || !language.startsWith("en"))) return 0;
    const quality = /natural|neural|premium|enhanced|siri/i.test(name) ? 3 : /google/i.test(name) ? 2 : 1;
    const indian = language === "en-in";
    const accent = hinglish ? (isHindi ? 3 : indian ? 2 : 0) : indian ? 3 : isHindi ? 2 : 1;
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
  // One sentence at a time, because Chrome cuts off a long one.
  for (const sentence of forSpeech(text)) {
    const speech = new SpeechSynthesisUtterance(sentence);
    if (voice) speech.voice = voice;
    speech.lang = voice?.lang ?? (/[\u0900-\u097F]/.test(text) ? "hi-IN" : "en-IN");
    window.speechSynthesis.speak(speech);
  }
}
