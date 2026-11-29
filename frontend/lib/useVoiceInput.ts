"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, isAbortError, transcribeSpeech } from "./api";
import {
  type ListeningState,
  pickRecordingType,
  startListening,
  track,
} from "./voiceInput";

export type VoiceStatus = "idle" | "listening" | "transcribing";

const NO_MIC = "Your browser cannot record here. Please type your question.";
const MIC_BLOCKED =
  "Microphone access was blocked. Allow it in your browser, or type.";
const HEARD_NOTHING =
  "I did not hear anything. Try again, or type your question.";
const NOT_UNDERSTOOD = "I could not understand that. Please try again or type.";
const FAILED =
  "Your speech could not be turned into text. Please try again or type.";

export interface VoiceInput {
  supported: boolean;
  status: VoiceStatus;
  /** Loudness from 0 to 1 while listening, for the wave. */
  level: number;
  error: string | null;
  start: () => void;
  /** Stop now and use what was said so far. */
  finish: () => void;
}

interface Recording {
  stream: MediaStream;
  recorder: MediaRecorder;
  context: AudioContext;
  frame: number;
  chunks: Blob[];
  state: ListeningState;
}

function loudness(
  analyser: AnalyserNode,
  samples: Float32Array<ArrayBuffer>,
): number {
  analyser.getFloatTimeDomainData(samples);
  let sum = 0;
  for (const value of samples) {
    sum += value * value;
  }
  return Math.sqrt(sum / samples.length);
}

/**
 * Records a spoken question in the browser, stops by itself after a pause, sends the
 * audio to the server for text, and hands the text to `onText`.
 */
export function useVoiceInput(
  userId: string,
  onText: (text: string) => void,
): VoiceInput {
  const [status, setStatus] = useState<VoiceStatus>("idle");
  const [level, setLevel] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const recording = useRef<Recording | null>(null);
  const controller = useRef<AbortController | null>(null);
  const onTextRef = useRef(onText);
  const [supported] = useState(
    () =>
      typeof window !== "undefined" &&
      typeof MediaRecorder !== "undefined" &&
      Boolean(navigator.mediaDevices?.getUserMedia),
  );

  useEffect(() => {
    onTextRef.current = onText;
  }, [onText]);

  const release = useCallback((current: Recording) => {
    cancelAnimationFrame(current.frame);
    current.stream.getTracks().forEach((item) => item.stop());
    void current.context.close();
    setLevel(0);
  }, []);

  const send = useCallback(
    async (audio: Blob) => {
      setStatus("transcribing");
      controller.current = new AbortController();
      try {
        const text = await transcribeSpeech(
          audio,
          userId,
          controller.current.signal,
        );
        setStatus("idle");
        if (text.trim()) {
          onTextRef.current(text.trim());
        } else {
          setError(NOT_UNDERSTOOD);
        }
      } catch (caught: unknown) {
        if (isAbortError(caught)) {
          return;
        }
        setStatus("idle");
        setError(caught instanceof ApiError ? caught.message : FAILED);
      }
    },
    [userId],
  );

  const stop = useCallback(
    (useAudio: boolean) => {
      const current = recording.current;
      if (!current) {
        return;
      }
      recording.current = null;
      current.recorder.onstop = () => {
        release(current);
        const audio = new Blob(current.chunks, {
          type: current.recorder.mimeType,
        });
        if (useAudio && current.state.heardSpeech && audio.size > 0) {
          void send(audio);
        } else {
          setStatus("idle");
          if (useAudio) {
            setError(HEARD_NOTHING);
          }
        }
      };
      current.recorder.stop();
    },
    [release, send],
  );

  const start = useCallback(async () => {
    if (!supported || recording.current) {
      setError(supported ? null : NO_MIC);
      return;
    }
    setError(null);
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      setError(MIC_BLOCKED);
      return;
    }
    const mimeType = pickRecordingType((type) =>
      MediaRecorder.isTypeSupported(type),
    );
    const recorder = new MediaRecorder(
      stream,
      mimeType ? { mimeType } : undefined,
    );
    const context = new AudioContext();
    const analyser = context.createAnalyser();
    analyser.fftSize = 1024;
    context.createMediaStreamSource(stream).connect(analyser);
    const samples = new Float32Array(analyser.fftSize);
    const current: Recording = {
      stream,
      recorder,
      context,
      frame: 0,
      chunks: [],
      state: startListening(performance.now()),
    };
    recorder.ondataavailable = (event) => {
      if (event.data.size > 0) {
        current.chunks.push(event.data);
      }
    };
    recording.current = current;
    recorder.start(250);
    setStatus("listening");

    const listen = () => {
      if (recording.current !== current) {
        return;
      }
      const value = loudness(analyser, samples);
      setLevel(Math.min(1, value * 8));
      current.state = track(current.state, value, performance.now());
      if (current.state.decision === "listen") {
        current.frame = requestAnimationFrame(listen);
      } else {
        stop(current.state.decision === "done");
      }
    };
    current.frame = requestAnimationFrame(listen);
  }, [stop, supported]);

  // Leaving the page stops the microphone and any upload.
  useEffect(
    () => () => {
      controller.current?.abort();
      const current = recording.current;
      if (current) {
        recording.current = null;
        current.recorder.onstop = null;
        current.recorder.stop();
        release(current);
      }
    },
    [release],
  );

  return {
    supported,
    status,
    level,
    error,
    start: () => void start(),
    finish: () => stop(true),
  };
}
