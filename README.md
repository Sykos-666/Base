# f3d_reverse — pacchetto di analisi (clean room)

Analisi **statica** di formati Autodesk Fusion 360. Nessun binario eseguito, nessun patching, nessun bypass di licenza.
Separazione clean room: questo pacchetto contiene **solo specifiche e dati osservabili**, utilizzabile come input per il Team B.

## Contenuto

| File | Descrizione |
|---|---|
| `SPECIFICA_F3D.md` | Formato `.f3d` completo: ZIP/Zstd, manifest, segmenti, BREP, `.protein`, `.tsm`, dizionario `typeId` |
| `SPECIFICA_CLASSI.md` | **Mappatura classe per classe** dei `BulkStream`: 260 classi, 173 famiglie strutturali, 1.565 archi |
| `SPECIFICA_SMT.md` | Formato `.smt` (ASM Neutron Text) e decodifica del modello di simulazione |
| `data/bulk_records.jsonl` | 30.161 record BulkStream dei 4 progetti (typeId, objId, stringhe, GUID, double) |
| `data/typeid_profile.csv` | 260 profili `segmento + typeId` con conteggi e firme |
| `data/class_layouts.json` | scheda per classe: istanze, lunghezze, firma strutturale, stringhe chiave |
| `data/class_families.json` | 173 famiglie di firma (le 260 classi non sono 260 formati) |
| `data/class_graph.csv` | grafo classe→classe (1.565 archi) ricostruito dai riferimenti `(objId<<8)` + `kind` |
| `data/protein_props.json` | Aspects dei 4 pacchetti materiale (schema, GUID, nome, campi) |
| `data/ns_class_catalog.json` | 1.712 classi C++ estratte dai moduli `Ns*10.dll`, per namespace |
| `data/smt_faces.csv` | 1.363 facce del body di simulazione (superficie, loop, coedge, tag) |
| `data/smt_vertices.csv` | 2.109 vertici (x, y, z) |
| `scripts/` | Parser riutilizzabili (Python 3.14 + `compression.zstd` di Fusion) |

## Requisiti

* Python 3.14 incluso in Fusion:
  `C:\Users\<user>\AppData\Local\Autodesk\webdeploy\production\<build>\Python\python.exe`
* In alternativa: 7-Zip ≥ 22 per estrarre i `.f3d` (Zstd metodo 93).

## Script

| Script | Funzione |
|---|---|
| `f3d_extract.py` | estrae un `.f3d` (Zstd) in albero di file |
| `f3d_parse.py` | manifest + Properties + struttura |
| `f3d_tokens.py` | tokenizzatore stringhe/gap nei `BulkStream.dat` |
| `f3d_tokenize.py` | **tokenizzatore definitivo**: record, riferimenti `(objId<<8)`+`kind`, firma strutturale |
| `f3d_class_map.py` | rigenera `class_layouts.json`, `class_families.json`, `class_graph.csv` |
| `f3d_records.py` | parser record `typeId/objId` + archi MetaStream |
| `f3d_export_dump.py` | genera tutti i dump in `data/` |
| `class_catalog.py` | estrae il catalogo classi dai moduli `Ns*10.dll` |
| `protein_tlv.py` | tokenizza i `.bin` degli asset materiale |
| `schemas_dump.py` | estrae gli `AssetSchema` XML |
| `smt_parse.py` / `smt_decode.py` / `smt_struct.py` | parsing e decodifica `.smt` |

## Provenienza dei campioni

* 4 documenti utente: `…\D6STQTYW4ULUKNCK\W.login\F\` — Assembly, Part, Generative, PCB
* Libreria standard viti: `…\Fusion\Server\Fusion\Configuration\Mechanical\Screws`
* Modello di simulazione: `…\W.login\Sim\ed7648caa4139ea8c7ceb73036872e36\scalaris\*.file.smt`
  SHA-256 `55B8C243281622C36B32C926B493EF062A9C115849F1A49924CEC5C28C79AB99`

## Avvertenza

I manifest dei documenti cloud includono path dell'autore e URN `urn:adsk.<redacted> Prima di condividere con il Team B vanno **redatti**. I dump in `data/` contengono solo struttura, GUID e nomi di proprietà — nessun path personale.
