"""agenticq out loud: speech in and out for the browser chat.

  speech.py    OpenAI's text-to-speech (gpt-4o-mini-tts), for an answer read out, and transcription
               (gpt-transcribe), for the mic - given the conversation so far as context
  call.py      the call: a realtime voice model in front of the analyst - its prompt, its tools
               (ask_data, stop_asking) and its session

No word lists and no corrector: a spoken question reaches the agent marked heard, and the agent reads
a misheard word by its sound and the data's own names. The edge (agenticq.edge.voice) serves them;
the page (ui/chat.js) conducts the call. examples/voice is a separate phone line, with its own copies.
"""
