/**
 * useSpeechRecognition.js
 * ========================
 * Custom React hook wrapping the browser's Web Speech API (SpeechRecognition).
 *
 * Supported browsers: Chrome, Edge, Safari 15+
 * NOT supported: Firefox (no SpeechRecognition without a flag)
 *
 * Usage:
 *   const { listening, transcript, interimText, error, supported,
 *           start, stop, reset } = useSpeechRecognition({ onResult, lang });
 *
 * onResult(finalText)  — called each time a final phrase is recognised
 */

import { useCallback, useEffect, useRef, useState } from 'react';

// Normalise vendor-prefixed API
const SpeechRecognition =
  window.SpeechRecognition || window.webkitSpeechRecognition || null;

export default function useSpeechRecognition({
  onResult,         // (finalTranscript: string) => void
  lang = 'en-IN',   // BCP-47 language tag  (hi-IN, en-IN, etc.)
  continuous = true,
  interimResults = true,
} = {}) {
  const [listening,    setListening]    = useState(false);
  const [transcript,   setTranscript]   = useState('');   // accumulated finals
  const [interimText,  setInterimText]  = useState('');   // live partial text
  const [error,        setError]        = useState('');

  const recogRef   = useRef(null);   // SpeechRecognition instance
  const onResultCb = useRef(onResult); // keep latest callback without re-subscribing

  // Keep ref in sync
  useEffect(() => { onResultCb.current = onResult; }, [onResult]);

  // ── Build the recognition instance once ────────────────────────────────────
  useEffect(() => {
    if (!SpeechRecognition) return;

    const sr = new SpeechRecognition();
    sr.lang           = lang;
    sr.continuous     = continuous;
    sr.interimResults = interimResults;

    sr.onstart = () => {
      setListening(true);
      setError('');
    };

    sr.onend = () => {
      setListening(false);
      setInterimText('');
    };

    sr.onerror = (e) => {
      // 'no-speech' is non-critical — just means silence detected
      if (e.error !== 'no-speech') {
        setError(`Speech error: ${e.error}`);
      }
      setListening(false);
    };

    sr.onresult = (e) => {
      let interim = '';
      let newFinal = '';

      for (let i = e.resultIndex; i < e.results.length; i++) {
        const result = e.results[i];
        if (result.isFinal) {
          newFinal += result[0].transcript;
        } else {
          interim += result[0].transcript;
        }
      }

      setInterimText(interim);

      if (newFinal.trim()) {
        setTranscript((prev) => prev + ' ' + newFinal.trim());
        onResultCb.current?.(newFinal.trim());
      }
    };

    recogRef.current = sr;

    return () => {
      sr.onstart = sr.onend = sr.onerror = sr.onresult = null;
      try { sr.abort(); } catch (_) {}
    };
  }, [lang, continuous, interimResults]);

  // ── Controls ───────────────────────────────────────────────────────────────
  const start = useCallback(() => {
    if (!recogRef.current) return;
    setError('');
    try {
      recogRef.current.start();
    } catch (e) {
      // Ignore "already started" errors
      if (!e.message?.includes('already started')) {
        setError(e.message);
      }
    }
  }, []);

  const stop = useCallback(() => {
    try { recogRef.current?.stop(); } catch (_) {}
  }, []);

  const reset = useCallback(() => {
    stop();
    setTranscript('');
    setInterimText('');
    setError('');
  }, [stop]);

  return {
    supported:   !!SpeechRecognition,
    listening,
    transcript,
    interimText,
    error,
    start,
    stop,
    reset,
  };
}
