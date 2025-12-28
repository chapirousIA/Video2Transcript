# Video2Transcript - Documentação Técnica

## Propósito do Projeto

O **Video2Transcript** é uma aplicação web Flask que transcreve vídeos locais em diversos formatos para texto traduzido em formato JSON. O projeto utiliza inteligência artificial para:
1. Extrair áudio de arquivos de vídeo
2. Transcrever o áudio usando o modelo Whisper da Groq
3. Traduzir a transcrição para múltiplos idiomas usando o modelo Gemma3 via Ollama (localmente)

## Estrutura do Projeto

```
Video2Transcript/
├── app.py                              # Servidor Flask com rotas da web API
├── main.py                             # Lógica principal de orquestração
├── progress_events.py                  # Sistema de eventos de progresso (SSE)
├── functions/                          # Módulos de processamento
│   ├── video_to_wav.py                # Extração de áudio do vídeo
│   ├── wav_to_16kwav.py               # Conversão para 16kHz (ótimo p/ Whisper)
│   ├── convertedwav_to_transcript.py  # Transcrição com Groq Whisper
│   ├── transcript_lan_covert.py       # Tradução com Ollama Gemma3
│   ├── process_long_video.py          # Divisão de vídeos longos em chunks
│   └── process_chunk.py               # Processamento individual de chunks
├── templates/
│   └── index.html                     # Interface web do usuário
├── static/
│   ├── script.js                      # Lógica do frontend
│   └── style.css                      # Estilos da interface
├── uploads/                           # Diretório temporário para uploads
└── outputs/                           # Diretório para transcrições JSON geradas
```

## Formatos de Vídeo Suportados

MP4, AVI, MOV, MKV, WMV, FLV, WEBM, TS, M4V, 3GP

## Idiomas Suportados para Tradução

Bengali, English, Hindi, Spanish, French, Portuguese, Português-Br, German, Russian, Italian, Dutch, Chinese (Simplified), Japanese, Korean, Arabic

---

# Detalhamento das Funções

## 1. app.py - Servidor Flask

### Funções Principais

#### `create_directories()`
**Propósito**: Cria os diretórios `uploads/` e `outputs/` se não existirem.

#### `allowed_file(filename)`
**Propósito**: Valida se a extensão do arquivo está na lista de formatos suportados.
**Retorna**: `bool`

#### `@app.route('/')` → `index()`
**Propósito**: Renderiza a interface web principal ([templates/index.html](templates/index.html)).

#### `@app.route('/process', methods=['POST'])` → `process()`
**Propósito**: Endpoint principal que processa o upload de vídeo.
**Fluxo**:
1. Recebe arquivo de vídeo e idioma alvo via FormData
2. Salva o vídeo em `uploads/`
3. Chama `process_video_to_transcript()` do [main.py](main.py)
4. Salva o resultado JSON em `outputs/`
5. Retorna URL de download
**Resposta**: `{'success': True, 'download_url': '/download/nome_transcript.json'}`

#### `@app.route('/download/<filename>')` → `download_file(filename)`
**Propósito**: Endpoint para download do arquivo JSON gerado.

---

## 2. main.py - Lógica Principal de Orquestração

### Funções Principais

#### `delete_files(file_paths: List[str]) -> bool`
**Propósito**: Deleta múltiplos arquivos temporários.
**Retorna**: `True` se todas as deleções tiverem sucesso.

#### `cleanup_temp_directories(base_path: str)`
**Propósito**: Remove diretórios temporários criados durante o processamento (`audio_chunks`, `temp_chunks`).

#### `process_video_to_transcript(video_path, target_language, use_chunks, chunk_duration) -> List[Dict]`
**Propósito**: Função principal que decide o método de processamento baseado na duração do vídeo.
**Lógica**:
- Se vídeo > 15 minutos (900s): usa `process_video_with_chunks()`
- Caso contrário: usa `process_video_single()`
**Retorna**: Lista de dicionários com campos `id`, `start`, `end`, `text`

#### `process_video_single(video_path, target_language) -> List[Dict]`
**Propósito**: Processa vídeos curtos como arquivo único.
**Fluxo**:
1. `video_to_wav()` - extrai áudio
2. `wav_to_16kwav()` - converte para 16kHz
3. `transcribe()` - transcreve com Whisper
4. `translate_list()` - traduz textos
5. Combina resultados mantendo timestamps originais
**Limpeza**: Deleta arquivos WAV temporários no `finally`

#### `process_video_with_chunks(video_path, target_language, chunk_duration) -> List[Dict]`
**Propósito**: Processa vídeos longos dividindo em chunks (padrão: 10 minutos).
**Fluxo**:
1. `process_video_long()` - divide vídeo em chunks de áudio
2. Para cada chunk: `process_single_chunk()`
3. `combine_chunks_results()` - une resultados ajustando timestamps
4. Delay de 1s entre chunks para sobrecarga
**Limpeza**: Remove diretório temporário e chama `cleanup_temp_directories()`

---

## 3. functions/video_to_wav.py

### `video_to_wav(video_path) -> str`
**Propósito**: Extrai o áudio de um arquivo de vídeo e salva como WAV.
**Biblioteca**: MoviePy (`VideoFileClip`)
**Codec**: `pcm_s16le` (WAV padrão)
**Saída**: `"output_audio.wav"`
**Erro**: Retorna o objeto de exceção se falhar.

---

## 4. functions/wav_to_16kwav.py

### `wav_to_16kwav(original_audio_path) -> str`
**Propósito**: Converte áudio WAV para 16kHz mono, formato ótimo para o modelo Whisper.
**Ferramenta**: FFmpeg via subprocess
**Parâmetros**:
- `-ar 16000`: Sample rate de 16kHz
- `-ac 1`: Mono (1 canal)
- `-c:a pcm_s16le`: Codec PCM 16-bit little-endian
- `-y`: Sobrescreve arquivo existente
**Saída**: `"audio_16k.wav"`
**Fallback**: Retorna o caminho original em caso de erro.

---

## 5. functions/convertedwav_to_transcript.py

### `transcribe(filename) -> List[Dict]`
**Propósito**: Transcreve áudio usando o modelo Whisper Large V3 da Groq.
**API**: Groq Client
**Modelo**: `whisper-large-v3`
**Formato de resposta**: `verbose_json` (retorna segments com timestamps)
**Retorna**: Lista de segments com campos:
```python
[
    {"id": 0, "seek": 0, "start": 0.0, "end": 1.5, "text": "...", "tokens": [...], "temperature": ...},
    ...
]
```

**⚠️ IMPORTANTE**: A API key está hardcoded no arquivo e deve ser configurada:
```python
client = Groq(api_key="your_groq_api_key_here")
```

---

## 6. functions/transcript_lan_covert.py

### Funções Auxiliares

#### `extract_translation(text) -> str`
**Propósito**: Extrai texto entre tags `<translation>` e `</translation>` da resposta da API.

#### `translate(text_to_translate, target_language) -> str`
**Propósito**: Traduz um texto para o idioma alvo usando Ollama Gemma3 localmente.
**API**: OpenAI client apontando para `http://localhost:11434/v1` (Ollama)
**Modelo**: `gemma3:12b`
**Mapeamento de idiomas**: Normaliza nomes de idiomas (ex: "portuguese-br" → "Portuguese (Brazil)")
**Retorna**: Texto traduzido ou string vazia em caso de erro.

#### `translate_list(texts, target_language) -> List[str]`
**Propósito**: Traduz uma lista de textos chamando `translate()` para cada item.
**Retorna**: Lista de traduções correspondentes.

---

## 7. functions/process_long_video.py

### Funções

#### `get_audio_duration(audio_path) -> float`
**Propósito**: Retorna a duração do áudio em segundos usando ffprobe.
**Retorna**: Duração em `float` ou `0` se falhar.

#### `split_audio_into_chunks(input_audio_path, chunk_duration, output_dir) -> List[str]`
**Propósito**: Divide um arquivo de áudio em múltiplos chunks de duração fixa.
**Parâmetros**:
- `chunk_duration`: Duração de cada chunk em segundos (padrão: 600s = 10 min)
- `output_dir`: Diretório para salvar os chunks (padrão: `"audio_chunks"`)
**Ferramenta**: FFmpeg via subprocess
**Retorna**: Lista de caminhos dos chunks criados.

#### `process_video_long(video_path, chunk_duration) -> Tuple[str, List[str]]`
**Propósito**: Converte vídeo para áudio e divide em chunks para processamento de vídeos longos.
**Fluxo**:
1. Cria diretório temporário
2. Extrai áudio do vídeo usando MoviePy
3. Divide áudio em chunks usando `split_audio_into_chunks()`
**Retorna**: `(main_audio_path, chunk_paths)`
**Limpeza**: Remove diretório temporário em caso de erro.

---

## 8. functions/process_chunk.py

### Funções

#### `process_single_chunk(chunk_path, target_language) -> List[Dict]`
**Propósito**: Processa um único chunk de áudio (transcrição + tradução).
**Fluxo**:
1. Converte para 16kHz com `wav_to_16kwav()`
2. Transcreve com `transcribe()`
3. Traduz em **batches de 10** para evitar problemas de memória
4. Combina resultados mantendo timestamps originais
5. Remove arquivo convertido temporário
**Retorna**: Lista de dicionários com `id`, `start`, `end`, `text` traduzido

#### `combine_chunks_results(chunks_results) -> List[Dict]`
**Propósito**: Combina resultados de múltiplos chunks em uma transcrição única.
**Lógica de combinação**:
- Adiciona índice do chunk ao ID para evitar conflitos: `"{chunk_index}_{original_id}"`
- Ajusta `start` e `end` somando o offset do chunk anterior
- O offset é o maior valor `end` do chunk anterior
**Retorna**: Lista única e ordenada de todos os segments

---

## 9. progress_events.py - Sistema de Progresso (SSE)

**Nota**: Este módulo define a infraestrutura para Server-Sent Events, mas atualmente o frontend usa simulação de progresso em vez de eventos reais do servidor.

### Funções

#### `progress_event(event_type, message, progress, total_chunks, current_chunk)`
**Propósito**: Envia um evento para a fila global de progresso.
**Event types**: `"start"`, `"completed"`, `"error"`

#### `event_stream()`
**Propósito**: Generator para Server-Sent Events que lê da `progress_queue`.
**Nota**: Há um bug na linha 34 (`event_type` não definido, deveria ser `event["type"]`).

#### `process_with_progress(video_path, language, callback)`
**Propósito**: Processa vídeo com relatório de progresso via eventos.
**Nota**: Função definida mas não utilizada no [app.py](app.py).

---

## 10. Frontend (templates/index.html + static/script.js)

### interface.html
- Formulário de upload com validação de formato
- Dropdown de seleção de idioma (15 idiomas)
- Barra de progresso visual com 4 etapas:
  - Extracting Audio
  - Converting Audio
  - Transcribing
  - Translating
- Área de resultados com link de download

### script.js
**Nota**: Atualmente usa simulação de progresso em vez de SSE real.

#### `simulateProcessing(videoName, language)`
**Propósito**: Simula visualmente o progresso enquanto aguarda o processamento real.
**Etapas**: 7 etapas visuais com 1.5s de intervalo cada

#### `processVideo(formData)`
**Propósito**: Faz a chamada real ao endpoint `/process` após simulação.
**Método**: `POST` com FormData
**Retorno**: JSON com `success` e `download_url` ou `error`

---

# Fluxo de Processamento Completo

```
┌─────────────────────────────────────────────────────────────────────┐
│ 1. Usuário faz upload via interface web (app.py)                    │
└──────────────────────────────┬──────────────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 2. main.py: process_video_to_transcript()                           │
│    - Obtém duração do vídeo com MoviePy                             │
│    - Decide: arquivo único OU chunks (se > 15 min)                  │
└──────────────────────────────┬──────────────────────────────────────┘
                               ▼
                 ┌─────────────┴─────────────┐
                 ▼                           ▼
    ┌──────────────────────┐    ┌──────────────────────────┐
    │ VÍDEO CURTO          │    │ VÍDEO LONGO (>15 min)    │
    │ (process_video_single│    │ (process_video_with_chunks│
    └──────────┬───────────┘    └────────────┬─────────────┘
               ▼                            ▼
    ┌──────────────────────┐    ┌──────────────────────────┐
    │ video_to_wav()       │    │ process_video_long()     │
    │ (MoviePy)            │    │ - video_to_wav()         │
    └──────────┬───────────┘    │ - split_audio_into_chunks│
               ▼                └────────────┬─────────────┘
    ┌──────────────────────┐                 ▼
    │ wav_to_16kwav()      │    ┌──────────────────────────┐
    │ (FFmpeg 16kHz mono)  │    │ Para cada chunk:         │
    └──────────┬───────────┘    │ process_single_chunk()   │
               ▼                └────────────┬─────────────┘
    ┌──────────────────────┐                 ▼
    │ transcribe()         │    ┌──────────────────────────┐
    │ (Groq Whisper)       │    │ 1. wav_to_16kwav()       │
    └──────────┬───────────┘    │ 2. transcribe()          │
               ▼                │ 3. translate_list()      │
    ┌──────────────────────┐    │    (batches de 10)       │
    │ translate_list()     │    └────────────┬─────────────┘
    │ (Ollama Gemma3:12b)  │                 ▼
    └──────────┬───────────┘    ┌──────────────────────────┐
               ▼                │ combine_chunks_results() │
    ┌──────────────────────┐    │ - Ajusta timestamps      │
    │ Retorna JSON         │    │ - Concatena segments     │
    └──────────┬───────────┘    └────────────┬─────────────┘
               ▼                            ▼
               └────────────┬───────────────┘
                            ▼
              ┌─────────────────────────────┐
              │ Salva em outputs/           │
              │ {nome}_transcript.json      │
              └────────────┬───────────────┘
                           ▼
              ┌─────────────────────────────┐
              │ Retorna URL de download     │
              └─────────────────────────────┘
```

---

# Formato do JSON de Saída

```json
[
    {
        "id": "0",
        "start": 0.0,
        "end": 1.5,
        "text": "Texto traduzido aqui"
    },
    {
        "id": "1",
        "start": 1.5,
        "end": 3.2,
        "text": "Próximo segmento traduzido"
    }
]
```

Para vídeos com chunks, os IDs incluem o índice do chunk: `"0_0"`, `"0_1"`, `"1_0"`, etc.

---

# Dependências Externas

## Serviços

1. **Groq API** (Whisper Large V3)
   - Usado para transcrição de áudio
   - Requer API key configurada em `functions/convertedwav_to_transcript.py`

2. **Ollama** (Gemma3:12b)
   - Executado localmente em `http://localhost:11434/v1`
   - Usado para tradução de textos
   - Requer: `ollama pull gemma3:12b`

## Bibliotecas Python

- `flask`: Servidor web
- `moviepy`: Extração de áudio de vídeos
- `groq`: Cliente da API Groq
- `openai`: Cliente para Ollama (compatibilidade OpenAI)
- `ffmpeg`: Processamento de áudio (via subprocess)

## Ferramentas de Sistema

- **FFmpeg**: Deve estar instalado no sistema e no PATH
- **Ollama**: Deve estar rodando localmente

---

# Pontos de Atenção

1. **API Key hardcoded**: A chave da Groq está exposta no código ([functions/convertedwav_to_transcript.py:4](functions/convertedwav_to_transcript.py#L4))
2. **SSE não implementado**: O módulo `progress_events.py` existe mas não é utilizado; o frontend usa simulação
3. **Bug no event_stream**: Variável `event_type` não definida na linha 34
4. **Limpeza de arquivos**: Arquivos temporários são deletados, mas pode haver residual em casos de erro
5. **Validação de idioma**: Mapeamento parcial em `transcript_lan_covert.py`
