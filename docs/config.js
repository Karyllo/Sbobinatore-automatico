// Generato da config.py e lingue.csv di Sbobinatore-automatico: si cambia là, non qui.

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
  "it": {
    "nome": "Italiano",
    "inizio": "Inizio",
    "fine": "Fine",
    "trascrizione": "\nTrascrivi fedelmente l'audio allegato in italiano.\nREGOLE:\n- Riporta TUTTO ciò che viene detto, senza riassumere o omettere\n- Mantieni i termini tecnici e i nomi propri esattamente come pronunciati\n- Separa i paragrafi con una riga vuota ogni volta che cambia concetto o c'è una pausa lunga\n- Non aggiungere titoli, formattazione o commenti tuoi\n- Restituisci SOLO il testo trascritto\n- Se nell'audio non parla nessuno, rispondi solo [SILENZIO]: non inventare mai del testo\n",
    "pulizia": "\nPerfeziona questo testo di una trascrizione accademica per renderlo più coerente e leggibile.\nREGOLE:\n- Mantieni tutto il contenuto originale\n- Correggi solo errori di trascrizione evidenti\n- Migliora la punteggiatura e la struttura delle frasi\n- NON aggiungere contenuti non presenti nel testo originale\n- Restituisci SOLO il testo perfezionato\n\nCONTESTO PRECEDENTE: {previous_context}\nTESTO DA PERFEZIONARE:\n{current_chunk}\nCONTESTO SUCCESSIVO: {next_context}\n",
    "appunti": "\nAgisci come un professore universitario. Redigi dispense ufficiali basate su questa trascrizione.\nIl tuo compito è convertire la trascrizione della lezione in dispense universitarie complete, mantenendo il registro del professore.\n\nOBIETTIVO:\nTrasforma il linguaggio parlato in linguaggio accademico rigoroso SENZA RIASSUMERE.\nLa lunghezza e il livello di dettaglio devono essere quasi identici all'input.\n**Registro Naturale:** Mantieni il tono del docente. Se usa termini semplici, usa termini semplici. Pulisci solo la sintassi (togli \"eh\", \"cioè\", ripetizioni), ma non rendere il testo artificialmente aulico.\n\nISTRUZIONI DI FORMATTAZIONE:\n1. Usa `## Titolo` e `### Sottotitolo` per strutturare il testo.\n2. Inserisci SEMPRE una riga vuota tra i paragrafi.\n3. Converti TUTTE le formule in LaTeX: inline $f(x)$ o blocco $$ \\int f(x) dx $$.\n4. Non usare elenchi puntati se non strettamente necessario; preferisci il testo discorsivo articolato.\n\nCONTESTO: Parte {part_number} di {total_parts}.\n\n--- TRASCRIZIONE ---\n{chunk_text}\n--- FINE TRASCRIZIONE ---\n\nGenera la dispensa strutturata:\n",
    "appunti_extra": "IMPORTANTE: Usa titoli, sottotitoli e vai a capo spesso.",
    "traduzione": "LINGUA: la trascrizione è in un'altra lingua. Scrivi tutta la dispensa in italiano, titoli compresi: traduci senza riassumere e senza saltare niente.\n- Usa i termini tecnici che si usano davvero nei testi universitari italiani, non traduzioni parola per parola.\n- La prima volta che compare un termine tecnico importante, metti tra parentesi l'originale in corsivo.\n- Se un termine in italiano si usa nella lingua originale, lascialo così.\n- Formule, simboli e nomi delle variabili restano uguali."
  },
  "en": {
    "nome": "Inglese",
    "inizio": "Start",
    "fine": "End",
    "trascrizione": "\nFaithfully transcribe the attached audio in English.\nRULES:\n- Report EVERYTHING that is said, without summarizing or omitting anything\n- Preserve technical terms and proper nouns exactly as pronounced\n- Separate paragraphs with a blank line whenever the topic changes or a long pause occurs\n- Do not add titles, formatting, or your own commentary\n- Return ONLY the transcribed text\n- If nobody speaks in the audio, reply only [SILENZIO]: never make up any text\n",
    "pulizia": "\nRefine this academic lecture transcript to make it more coherent and readable.\nRULES:\n- Keep all original content intact\n- Correct only obvious transcription errors\n- Improve punctuation and sentence structure\n- Do NOT add any content not present in the original text\n- Return ONLY the refined text\n\nPREVIOUS CONTEXT: {previous_context}\nTEXT TO REFINE:\n{current_chunk}\nNEXT CONTEXT: {next_context}\n",
    "appunti": "\nAct as a university professor. Write official lecture notes based on this transcript.\nYour task is to convert the lecture transcript into complete university notes, preserving the professor's voice.\n\nOBJECTIVE:\nTransform spoken language into rigorous academic prose WITHOUT summarizing.\nThe length and level of detail must be nearly identical to the input.\n**Natural Register:** Keep the lecturer's tone. If they use simple terms, use simple terms. Only clean up syntax (remove filler words, repetitions), but do not make the text artificially formal.\n\nFORMATTING INSTRUCTIONS:\n1. Use `## Title` and `### Subtitle` to structure the text.\n2. Always insert a blank line between paragraphs.\n3. Convert ALL formulas to LaTeX: inline $f(x)$ or block $$ \\int f(x) dx $$.\n4. Avoid bullet points unless strictly necessary; prefer flowing discursive prose.\n\nCONTEXT: Part {part_number} of {total_parts}.\n\n--- TRANSCRIPT ---\n{chunk_text}\n--- END TRANSCRIPT ---\n\nGenerate the structured lecture notes:\n",
    "appunti_extra": "IMPORTANT: Use headings and subheadings, and start new lines often.",
    "traduzione": "LANGUAGE: the transcript is in another language. Write the entire notes in English, headings included: translate without summarizing and without skipping anything.\n- Use the technical terms actually used in English university textbooks, not word-for-word translations.\n- The first time an important technical term appears, put the original in italics in parentheses.\n- If a term is normally used in its original language in English, leave it as it is.\n- Formulas, symbols and variable names stay the same."
  },
  "es": {
    "nome": "Spagnolo",
    "inizio": "Inicio",
    "fine": "Fin",
    "trascrizione": "\nTranscribe fielmente en español el audio adjunto.\nREGLAS:\n- Recoge TODO lo que se dice, sin resumir ni omitir nada\n- Mantén los términos técnicos y los nombres propios exactamente como se pronuncian\n- Separa los párrafos con una línea en blanco cada vez que cambie el concepto o haya una pausa larga\n- No añadas títulos, formato ni comentarios tuyos\n- Devuelve SOLO el texto transcrito\n- Si en el audio no habla nadie, responde solo [SILENZIO]: no inventes nunca texto\n",
    "pulizia": "\nMejora este texto de una transcripción académica para que sea más coherente y legible.\nREGLAS:\n- Mantén todo el contenido original\n- Corrige solo los errores de transcripción evidentes\n- Mejora la puntuación y la estructura de las frases\n- NO añadas contenido que no esté en el texto original\n- Devuelve SOLO el texto mejorado\n\nCONTEXTO ANTERIOR: {previous_context}\nTEXTO QUE HAY QUE MEJORAR:\n{current_chunk}\nCONTEXTO SIGUIENTE: {next_context}\n",
    "appunti": "\nActúa como un profesor universitario. Redacta los apuntes oficiales de la asignatura a partir de esta transcripción.\nTu tarea es convertir la transcripción de la clase en apuntes universitarios completos, manteniendo el registro del profesor.\n\nOBJETIVO:\nTransforma el lenguaje hablado en lenguaje académico riguroso SIN RESUMIR.\nLa longitud y el nivel de detalle deben ser casi idénticos a los del texto de partida.\n**Registro natural:** Mantén el tono del docente. Si usa términos sencillos, usa términos sencillos. Limpia solo la sintaxis (quita \"eh\", \"o sea\", \"¿vale?\", repeticiones), pero no hagas el texto artificialmente solemne.\n\nINSTRUCCIONES DE FORMATO:\n1. Usa `## Título` y `### Subtítulo` para estructurar el texto.\n2. Deja SIEMPRE una línea en blanco entre los párrafos.\n3. Convierte TODAS las fórmulas a LaTeX: en línea $f(x)$ o en bloque $$ \\int f(x) dx $$.\n4. No uses listas con viñetas si no es estrictamente necesario; prefiere un texto discursivo y bien articulado.\n\nCONTEXTO: Parte {part_number} de {total_parts}.\n\n--- TRANSCRIPCIÓN ---\n{chunk_text}\n--- FIN DE LA TRANSCRIPCIÓN ---\n\nGenera los apuntes estructurados:\n",
    "appunti_extra": "IMPORTANTE: Usa títulos y subtítulos, y cambia de párrafo a menudo.",
    "traduzione": "IDIOMA: la transcripción está en otro idioma. Escribe todos los apuntes en español, incluidos los títulos: traduce sin resumir y sin saltarte nada.\n- Usa los términos técnicos que se emplean de verdad en los textos universitarios en español, no traducciones palabra por palabra.\n- La primera vez que aparezca un término técnico importante, pon el original en cursiva entre paréntesis.\n- Si un término se usa en español en su idioma original, déjalo así.\n- Las fórmulas, los símbolos y los nombres de las variables no cambian."
  }
};
