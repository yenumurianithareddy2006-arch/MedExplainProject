import { useCallback, useEffect, useRef, useState } from 'react'

export function useSpeech(lang = 'en') {
  const [listening, setListening] = useState(false)
  const [speaking, setSpeaking] = useState(false)
  const recognitionRef = useRef(null)

  const sttSupported =
    typeof window !== 'undefined' &&
    ('SpeechRecognition' in window || 'webkitSpeechRecognition' in window)
  const ttsSupported = typeof window !== 'undefined' && 'speechSynthesis' in window

  const startListening = useCallback(
    (onTranscript) => {
      if (!sttSupported) return false
      try {
        if (recognitionRef.current) {
          recognitionRef.current.stop()
        }
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
        const rec = new SpeechRecognition()
        rec.lang = lang === 'te' ? 'te-IN' : 'en-IN'
        rec.interimResults = false
        rec.maxAlternatives = 1

        rec.onstart = () => setListening(true)
        rec.onend = () => setListening(false)
        rec.onerror = () => setListening(false)
        rec.onresult = (event) => {
          const transcript = event.results?.[0]?.[0]?.transcript || ''
          if (transcript && onTranscript) onTranscript(transcript)
        }
        recognitionRef.current = rec
        rec.start()
        return true
      } catch {
        setListening(false)
        return false
      }
    },
    [lang, sttSupported]
  )

  const stopListening = useCallback(() => {
    try {
      recognitionRef.current?.stop()
    } catch {
      // ignore
    }
    setListening(false)
  }, [])

  const speak = useCallback(
    (text, overrideLang) => {
      if (!ttsSupported || !text) return false
      try {
        window.speechSynthesis.cancel()
        const targetLang = overrideLang || lang
        const utterance = new SpeechSynthesisUtterance(text)
        utterance.lang = targetLang === 'te' ? 'te-IN' : 'en-IN'
        utterance.rate = 0.96

        const voices = window.speechSynthesis.getVoices() || []
        const exact = voices.find((v) =>
          v.lang.toLowerCase().startsWith(targetLang === 'te' ? 'te' : 'en-in')
        )
        const fallback = voices.find((v) =>
          v.lang.toLowerCase().startsWith(targetLang === 'te' ? 'te' : 'en')
        )
        if (exact) utterance.voice = exact
        else if (fallback) utterance.voice = fallback

        utterance.onstart = () => setSpeaking(true)
        utterance.onend = () => setSpeaking(false)
        utterance.onerror = () => setSpeaking(false)
        window.speechSynthesis.speak(utterance)
        return true
      } catch {
        setSpeaking(false)
        return false
      }
    },
    [lang, ttsSupported]
  )

  const stopSpeaking = useCallback(() => {
    if (ttsSupported) {
      window.speechSynthesis.cancel()
    }
    setSpeaking(false)
  }, [ttsSupported])

  useEffect(() => {
    return () => {
      try {
        recognitionRef.current?.stop()
      } catch {
        // ignore
      }
    }
  }, [])

  return {
    sttSupported,
    ttsSupported,
    listening,
    speaking,
    startListening,
    stopListening,
    speak,
    stopSpeaking,
  }
}

export function playReminderChime() {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext
    if (!AudioCtx) return
    const ctx = new AudioCtx()
    const now = ctx.currentTime
    const freqs = [587.33, 880] // D5 -> A5 gentle chime
    freqs.forEach((f, idx) => {
      const osc = ctx.createOscillator()
      const gain = ctx.createGain()
      osc.type = 'sine'
      osc.frequency.setValueAtTime(f, now + idx * 0.22)
      gain.gain.setValueAtTime(0.001, now + idx * 0.22)
      gain.gain.exponentialRampToValueAtTime(0.14, now + idx * 0.22 + 0.04)
      gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.22 + 0.35)
      osc.connect(gain)
      gain.connect(ctx.destination)
      osc.start(now + idx * 0.22)
      osc.stop(now + idx * 0.22 + 0.38)
    })
  } catch {
    // ignore autoplay restriction
  }
}
