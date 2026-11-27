"use client";

import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
} from "react";

import {
  parseVoiceSettings,
  readVoiceRaw,
  speakableText,
  subscribeVoice,
  type VoiceSettings,
} from "./voice";

function isSupported(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

const noSubscription = () => () => {};

/** False on the server and in browsers without a built-in voice. */
export function useSpeechSupported(): boolean {
  return useSyncExternalStore(noSubscription, isSupported, () => false);
}

/** The stored voice settings. Re-renders when they are saved. */
export function useVoiceSettings(): VoiceSettings {
  const raw = useSyncExternalStore(subscribeVoice, readVoiceRaw, () => null);
  return useMemo(() => parseVoiceSettings(raw), [raw]);
}

/** The voices this browser offers. Some browsers load the list a moment after the page. */
export function useBrowserVoices(): SpeechSynthesisVoice[] {
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  useEffect(() => {
    if (!isSupported()) {
      return;
    }
    const synth = window.speechSynthesis;
    const load = () => setVoices(synth.getVoices());
    load();
    synth.addEventListener("voiceschanged", load);
    return () => synth.removeEventListener("voiceschanged", load);
  }, []);
  return voices;
}

export interface Speech {
  speaking: boolean;
  /** Set when the browser could not read the text aloud. */
  failed: boolean;
  speak: (answer: string) => void;
  stop: () => void;
}

/** Reads text aloud. Speaking stops when the component goes away. */
export function useSpeech(settings: VoiceSettings): Speech {
  const [speaking, setSpeaking] = useState(false);
  const [failed, setFailed] = useState(false);
  // The utterance being spoken now. Events of an older one are ignored, and the reference
  // keeps the browser from throwing the object away before it has finished.
  const currentRef = useRef<SpeechSynthesisUtterance | null>(null);

  const stop = useCallback(() => {
    currentRef.current = null;
    if (isSupported()) {
      window.speechSynthesis.cancel();
    }
    setSpeaking(false);
  }, []);

  const speak = useCallback(
    (answer: string) => {
      const text = speakableText(answer);
      if (!isSupported() || !text) {
        return;
      }
      const synth = window.speechSynthesis;
      synth.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.rate = settings.rate;
      const voice = synth
        .getVoices()
        .find((item) => item.name === settings.voiceName);
      if (voice) {
        utterance.voice = voice;
        utterance.lang = voice.lang;
      }
      utterance.onend = () => {
        if (currentRef.current === utterance) {
          currentRef.current = null;
          setSpeaking(false);
        }
      };
      utterance.onerror = (event) => {
        if (currentRef.current !== utterance) {
          return;
        }
        currentRef.current = null;
        setSpeaking(false);
        // "canceled" and "interrupted" are our own stop, not a failure.
        if (event.error !== "canceled" && event.error !== "interrupted") {
          setFailed(true);
        }
      };
      currentRef.current = utterance;
      setFailed(false);
      setSpeaking(true);
      synth.speak(utterance);
    },
    [settings.rate, settings.voiceName],
  );

  useEffect(() => stop, [stop]);

  return { speaking, failed, speak, stop };
}
