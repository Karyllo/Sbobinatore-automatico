// Prompt e modelli presi da Sbobinatore-automatico/config.py.

// Se un modello non esiste più, cambia il nome qui. Per trascrivere: solo modelli con "transcribe" nel nome.
export const MODELLI = {
  "trascrizione": [
    "gemini-transcribe-1",
    "gemini-3.5-transcribe"
  ],
  "pulizia": "gemini-flash-lite-latest",
  "appunti": [
    "gemini-4-helium",
    "gemini-4-hydrogen"
  ]
};

export const PROMPT = {
  "en": {
    "transcriber": "\nFaithfully transcribe the attached audio in English.\nRULES:\n- Report EVERYTHING that is said, without summarizing or omitting anything\n- Preserve technical terms and proper nouns exactly as pronounced\n- Separate paragraphs with a blank line whenever the topic changes or a long pause occurs\n- Do not add titles, formatting, or your own commentary\n- Return ONLY the transcribed text\n- If nobody speaks in the audio, reply only [SILENZIO]: never make up any text\n",
    "refiner": "\nRefine this academic lecture transcript to make it more coherent and readable.\nRULES:\n- Keep all original content intact\n- Correct only obvious transcription errors\n- Improve punctuation and sentence structure\n- Do NOT add any content not present in the original text\n- Return ONLY the refined text\n\nPREVIOUS CONTEXT: {previous_context}\nTEXT TO REFINE:\n{current_chunk}\nNEXT CONTEXT: {next_context}\n",
    "notes_generator": "\nAct as a university professor. Write official lecture notes based on this transcript.\nYour task is to convert the lecture transcript into complete university notes, preserving the professor's voice.\n\nOBJECTIVE:\nTransform spoken language into rigorous academic prose WITHOUT summarizing.\nThe length and level of detail must be nearly identical to the input.\n**Natural Register:** Keep the lecturer's tone. If they use simple terms, use simple terms. Only clean up syntax (remove filler words, repetitions), but do not make the text artificially formal.\n\nFORMATTING INSTRUCTIONS:\n1. Use `## Title` and `### Subtitle` to structure the text.\n2. Always insert a blank line between paragraphs.\n3. Convert ALL formulas to LaTeX: inline $f(x)$ or block $$ \\int f(x) dx $$.\n4. Avoid bullet points unless strictly necessary; prefer flowing discursive prose.\n\nCONTEXT: Part {part_number} of {total_parts}.\n\n--- TRANSCRIPT ---\n{chunk_text}\n--- END TRANSCRIPT ---\n\nGenerate the structured lecture notes:\n"
  },
  "it": {
    "transcriber": "\nTrascrivi fedelmente l'audio allegato in italiano.\nREGOLE:\n- Riporta TUTTO ciò che viene detto, senza riassumere o omettere\n- Mantieni i termini tecnici e i nomi propri esattamente come pronunciati\n- Separa i paragrafi con una riga vuota ogni volta che cambia concetto o c'è una pausa lunga\n- Non aggiungere titoli, formattazione o commenti tuoi\n- Restituisci SOLO il testo trascritto\n- Se nell'audio non parla nessuno, rispondi solo [SILENZIO]: non inventare mai del testo\n",
    "refiner": "\nPerfeziona questo testo di una trascrizione accademica per renderlo più coerente e leggibile.\nREGOLE:\n- Mantieni tutto il contenuto originale\n- Correggi solo errori di trascrizione evidenti\n- Migliora la punteggiatura e la struttura delle frasi\n- NON aggiungere contenuti non presenti nel testo originale\n- Restituisci SOLO il testo perfezionato\n\nCONTESTO PRECEDENTE: {previous_context}\nTESTO DA PERFEZIONARE:\n{current_chunk}\nCONTESTO SUCCESSIVO: {next_context}\n",
    "notes_generator": "\nAgisci come un professore universitario. Redigi dispense ufficiali basate su questa trascrizione.\nIl tuo compito è convertire la trascrizione della lezione in dispense universitarie complete, mantenendo il registro del professore.\n\nOBIETTIVO:\nTrasforma il linguaggio parlato in linguaggio accademico rigoroso SENZA RIASSUMERE.\nLa lunghezza e il livello di dettaglio devono essere quasi identici all'input.\n**Registro Naturale:** Mantieni il tono del docente. Se usa termini semplici, usa termini semplici. Pulisci solo la sintassi (togli \"eh\", \"cioè\", ripetizioni), ma non rendere il testo artificialmente aulico.\n\nISTRUZIONI DI FORMATTAZIONE:\n1. Usa `## Titolo` e `### Sottotitolo` per strutturare il testo.\n2. Inserisci SEMPRE una riga vuota tra i paragrafi.\n3. Converti TUTTE le formule in LaTeX: inline $f(x)$ o blocco $$ \\int f(x) dx $$.\n4. Non usare elenchi puntati se non strettamente necessario; preferisci il testo discorsivo articolato.\n\nCONTESTO: Parte {part_number} di {total_parts}.\n\n--- TRASCRIZIONE ---\n{chunk_text}\n--- FINE TRASCRIZIONE ---\n\nGenera la dispensa strutturata:\n"
  }
};
