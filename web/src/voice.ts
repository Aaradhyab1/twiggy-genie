// Browsers build this in, but TypeScript doesn't describe it, and Chrome uses a prefix.
type Recognition = {
  lang: string;
  start: () => void;
  onresult: (event: { results: { transcript: string }[][] }) => void;
  onerror: (event: { error: string }) => void;
  onend: () => void;
};
const browser = window as unknown as Record<string, (new () => Recognition) | undefined>;
const SpeechRecognition = browser.SpeechRecognition ?? browser.webkitSpeechRecognition;

export const canListen = !!SpeechRecognition;

/** Returns what was said, or nothing after a silence. */
export function listen(): Promise<string> {
  return new Promise((resolve, reject) => {
    const recognition = new SpeechRecognition!();
    recognition.lang = "en-IN";
    recognition.onresult = (event) => resolve(event.results[0][0].transcript);
    recognition.onerror = ({ error }) => (error === "no-speech" ? resolve("") : reject(error));
    // Does nothing if one of the others came first.
    recognition.onend = () => resolve("");
    window.speechSynthesis.cancel();
    recognition.start();
  });
}

export function speak(text: string) {
  const speech = new SpeechSynthesisUtterance(text.replaceAll("**", ""));
  speech.lang = /[\u0900-\u097F]/.test(text) ? "hi-IN" : "en-IN";
  window.speechSynthesis.speak(speech);
}
