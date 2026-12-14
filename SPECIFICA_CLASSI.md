# Specifica delle classi `BulkStream` — mappatura classe per classe

**Ambito:** `FusionDesignSegmentType1`, `FusionACTSegmentType1`, `FusionBrowserSegmentType1`
**Corpus:** 4 documenti (Assembly, Part, Generative, PCB) + libreria viti → **30.161 record**, **260 classi** `(segmento, typeId)`
**Metodo:** analisi statica dei payload; nessuna esecuzione, nessun patching.
**Artefatti:** `data/class_layouts.json`, `data/class_families.json`, `data/class_graph.csv`, `scripts/f3d_tokenize.py`

---

## 1. Metodo e livello di affidabilità

Ogni payload è una sequenza di campi tipizzati senza intestazione di schema. La segmentazione si fa con un **tokenizzatore greedy con lookahead** (`scripts/f3d_tokenize.py`), che a ogni posizione sceglie il taglio che lascia leggibili i token successivi, fra:

| Token | Codifica | Marca |
|---|---|---|
| stringa ASCII | `[u32 len][len byte]` | `S` |
| stringa UTF-16LE | `[u32 len][len×2 byte]` | `W` |
| riferimento oggetto | `u64` = objId nei bit alti, `kind` nei 8 bit bassi | `R` |
| double | `f64` LE | `F` |
| intero | `u32`/`u64` LE | `I` |
| byte | 1 byte | `B` |

La **firma strutturale** è la run-length dei token: es. `S I S I B` = stringa, intero, stringa, intero, byte.
Quando più istanze della stessa classe hanno firma identica, la mappatura è affidabile; le classi con payload a lunghezza variabile sono marcate come tali.

| Livello | Significato |
|---|---|
| **alta** | nome dedotto da stringhe nel payload + firma stabile su ≥ 10 istanze |
| **media** | nome dedotto da stringhe, struttura stabile ma pochi esempi, oppure nome dedotto dal grafo |
| **bassa** | struttura stabile, nessuna stringa parlante: classe localizzata ma non nominata |
| **n/d** | payload quasi tutto binario (bit-packed): struttura non segmentabile |

> **Avvertenza tecnica.** La coda di molti payload è **bit-packed** (booleani compattati, interi a larghezza variabile): i valori `u32` letti byte-aligned risultano multipli di 256 (`0x100`, `0x200`, `0x300`, `0x10100`). In quei tratti gli offset sono **approssimati**: la firma è corretta, il singolo campo no. Le classi interessate si riconoscono in `class_layouts.json` dal campo `skeleton_share` < 0,8.

---

## 2. Codifica dei riferimenti — verificata

Nei payload i riferimenti ad altri oggetti sono `u64` con **objId nei bit alti e un tag di relazione nei 8 bit bassi**:

```
ref = (objId << 8) | kind
```

Verifica sul progetto AirFryer (segmento Design, 12.080 record):

| kind | occorrenze | interpretazione osservata |
|---|---|---|
| `0` | 240.792 | riferimento generico / debole |
| `1` | 51.743 | riferimento forte (proprietario → figlio) |
| `2` | 2.248 | variante |
| `3` | 2.127 | variante |
| `6` | 1.627 | variante |
| `255` | 1.363 | **nulla** (coincide con il numero di facce del BREP: sentinella) |
| altri (7, …) | 2.356 | — |
| **totale** | **302.256** | |

Con questa regola si ricostruisce il **grafo diretto fra classi**: 1.565 archi (→ `data/class_graph.csv`, §5).

---

## 3. Famiglie strutturali

Le 260 classi non sono 260 formati distinti: collassano in **173 firme**. Le 20 famiglie principali coprono il **65,2 %** dei record Design (19.382 su 29.745).

### 3.1 Design — `FusionDesignSegmentType1`

| Fam | Record | Classi | typeId | len | Firma | Lettura |
|---|---:|---:|---|---:|---|---|
| **D01** | 4.598 | 3 | 256, 263, 287 | 21 | `S I S I B` | nodo con due interi (riferimento + stato) |
| **D02** | 2.263 | 3 | 258, 262, 265 | 15 | `S R B*3` | **nodo con un solo riferimento in uscita** (es. `SketchesRoot`) |
| **D03** | 1.577 | 1 | 264 | 63 | `S I S R S*2 I S*5 B*3` | nodo con 1 rif + nomi: contenitore di entità |
| **D04** | 1.505 | 2 | 276, 333 | 43 | `S*4 R B*5 I S B*2` | foglia con 4 stringhe + 1 rif (istanza/occorrenza) |
| **D05** | 1.479 | 3 | 297, 305, 370 | 18 | `S R S B*2` | **rif + nome**: collegamento nominato |
| **D06** | 1.058 | 2 | 294, 311 | 410 | `S I*99 R B*2` | tabella di 99 interi: libreria componenti PCB |
| **D07** | 636 | 1 | 439 | 72 | `S*7 B I S B I S I S I B*2` | record PCB (`PCBHole`) |
| **D08** | 624 | 2 | 286, 298 | 62 | `S*2 I R B*7 I R B*5 I S B*2` | **tabella di configurazione** (`DesignConfigurationTableSerializerTrigger`) |
| **D09** | 621 | 3 | 285, 319, 324 | 5 | `S B` | **chiave → valore**: proprietà generiche |
| **D10** | 576 | 1 | 390 | 86 | `S I*2 S I R S*2 R I B I*2 S I S B` | nodo con 2 rif + nomi |
| **D11** | 569 | 3 | 268, 347, 377 | 9 | `S B I` | proprietà con indice |
| **D12** | 504 | 1 | 403 | 158 | `S I*2 B*4 I B*20 I B I S*2 I B F*2 S*4 I S*2 B F I*2 S*2 R B*3` | **tabella `pt_tag`** |
| **D13** | 498 | 1 | 416 | 33 | `S I*2 S I S B` | `EntityGenesis` (con angolo, es. `93 deg`) |
| **D14** | 482 | 2 | 342, 422 | 44 | `S I*2 S I S I S` | nodo con 3 interi |
| **D15** | 436 | 4 | 293, 395, 397, 402 | 22 | `S I*2 S B*2` | nome + 2 interi (istanza componente) |
| **D16** | 416 | 1 | 385 | 144 | `S I S I R B I*5 S*2 I B I*6 S W*2 S*2 I S*2` | nodo con unità (`mm`, `deg`) |
| **D17** | 397 | 1 | 449 | 44 | `S B I*2 S I S R B*3` | feature (`Fillet`) |
| **D18** | 392 | 4 | 284, 348, 440, 454 | 18 | `S I S B*2` | nome + GUID (`ProgenitorIdentifier`) |
| **D19** | 376 | 1 | 394 | 654 | `S*3 I*2 S I (B*8 I S I)*6 …` | **tabella a 6 blocchi ripetuti** |
| **D20** | 375 | 8 | 267, 292, 358, 361, 372, 380, 381, 438 | 30–437 | `S*4 B I S B` | **root di collezione** (`BodiesRoot`, `ComponentsRoot`) |
| **D21** | 345 | 1 | 328 | 540 | `S I*6 (S I B I*3)*…` | ricetta `body_recipe_data` (piatta) |
| **D22** | 314 | 1 | 476 | 89 | `S I*2 S I B F R I B I S I R S R B*3` | nodo con 2 rif + unità |
| **D23** | 312 | 5 | 312, 341, 411, 420, 463 | 12–22 | `S I S B*2` | entità geometriche semplici (`Face`, `Plane`) |
| **D24** | 307 | 2 | 325, 337 | 18 | `S*2 R B*2` | `NamedTrackedEntitySet` (variante) |
| **D25** | 309 | 2 | 279, 281 | 264 | `S*2 I R B*7 I R B*5 I S B*2` | `DesignConfigurationTable` |
| **D26** | 264 | 2 | 279, 281 | 264 | `S*2 I R B*7 I R B*5 I S B*2` | (alias D25 — stessa firma) |
| **D27** | 262 | 1 | 345 | 210 | `S I*2 S I*2 R I S I S I*2 S R S*3` | sketch PCB (`Silkscreen`/`Pad`/`Text`) |
| **D28** | 244 | 1 | 366 | 104 | `S R I*3 S*2 I*2 R S*3 B*2` | `arrangementsContainer` |
| **D29** | 242 | 1 | 322 | 654 | `S*3 I*2 S I (B*8 I S I)*6…` | tabella indice (alias D19) |

> Le famiglie **D23–D29** aggiungono ~1.400 record (4,7 %) coprendo entità geometriche semplici, tabelle di configurazione e indici.

### 3.2 ACT — `FusionACTSegmentType1` (4 famiglie, 339 record)

| Fam | Record | typeId | len | Firma |
|---|---:|---|---:|---|
| **A01** | 277 | 256 | 374 | `S I*2 B*8 I*19 S W S W S W` |
| **A02** | 58 | 258 | 558 | `S I*2 B*8 I*19 S W S W S W S W S W` |
| **A03** | 3 | 260 | 1.512 | `S I*2 S I (B I*3 R B I*5 S I B I*3 S I B I*3 R B I*5)*` |
| **A04** | 1 | 261 | 2.433 | `S I*2 S I (B I*4 S I B I*4 S I B I*4)*` |

### 3.3 Browser — `FusionBrowserSegmentType1` (10 famiglie, 77 record)

| Fam | Record | Classi | typeId | len | Firma |
|---|---:|---:|---|---:|---|
| **B01** | 37 | **21** | 256, 260, 261, 266…295 | 92 | `S I*2 S I S R I S I S I*2 S R S*3` |
| **B02** | 17 | 1 | 269 | 465 | `S I*5 S B I*3 S R I*2 S B I*2 S I*4 …` |
| **B03** | 7 | 4 | 262, 278, 284, 293 | 153–168 | `S I*2 S I*2 R I S I S I*2 S R S*3` |
| **B04** | 4 | 2 | 264, 272 | 103 | `S I*2 S I S I B I*2 S I S I S I R I S*3 B*2` |
| **B05** | 3 | 2 | 265, 288 | 87 | `S I*3 S*2 I S R I*2 S*2 I S*3 B*3` |
| **B06** | 2 | 1 | 271 | 1.542 | `S I (S I*3 S I*2 S*2 I S B I*2 S I*2 R B I)*` |
| **B07** | 2 | 1 | 274 | 25 | `S B` |
| **B08** | 2 | 1 | 276 | 92 | `S I R I*2 R I S I S I*2 S R S*3` |
| **B09** | 2 | 1 | 292 | 214 | `… B*75 …` (payload binario) |
| **B10** | 1 | 1 | 282 | 1.100 | `S I (S I*3 S I*2 S*2 I S B I*2 S I S I R I)*` |

> **B01 è la scoperta più utile del segmento Browser:** 21 `typeId` distinti condividono *una sola* struttura da 92 byte. Sono la stessa classe (`BrowserEntry`) registrata una volta per tipo di voce. Conseguenza per il Team B: nel Browser **non serve un parser per typeId**, serve un parser per *famiglia* + una tabella nome→typeId.

---

## 4. Schede per classe

### 4.1 Design — classi identificate con certezza (stringhe nel payload)

#### `460` — AssetSettings · 25 ist. · len 109/475 · **alta**
```
S*2 I S B*2 F I R B I S I B F I R B I*2 S I S
```
Stringa `'AssetSettings'`. Contiene `f64 0.001` (tolleranza lineare, la stessa del manifest), un `u32 = 3`, e **2 riferimenti `kind=1`** verso `265` (`SketchesRoot`) e `297`. Rappresenta le impostazioni di documento/asset (unità, tolleranze, root di disegno).

#### `466` — ProteinAssetManager · 25 ist. · len 154…1.955 · **alta**
```
S I (S I*5 S*3 I*2 R S I*2 S*3 I*2 R S I*2 S*4 I R)*
```
Stringhe: `'ProteinAssetManager'`, `'ProteinAsset.7af1e7bb-…​.protein'`, `'CBF2EEAB-…_Post2015_Post2015'`.
È l'**indice dei pacchetti materiale**: per ogni asset un blocco con nome file `.protein`, GUID e conteggi. Punta a `465` (112 archi), `468`, `394`, `452`.
→ Collegamento diretto con `SPECIFICA_F3D.md` §8: qui stanno i riferimenti ai `ProteinAssets.BlobParts/*.protein`.

#### `465` — ProteinAssetManager (variante compatta) · 2 ist. · len 507 · **alta**
`S I*121` — 121 interi consecutivi, nessuna stringa. È la forma "tabella" dello stesso manager: elenco di id degli asset, senza metadati.

#### `467` — nodo di collegamento geometrico · 10 ist. · len 21 (modale) · **bassa**
`S*2 I S B`. **Nessuna stringa** nel payload: la classe è localizzata per firma ma non nominabile staticamente.
Contiene una catena di riferimenti `kind=1` verso altri oggetti del segmento ed è una delle poche classi con 1 istanza per documento. Nei payload di altri progetti la lunghezza sale (es. 358 byte) mantenendo la testa `S*2 I S`.
→ Correzione rispetto alla bozza 1.1 della specifica `.f3d`, dove era descritta come "riferimento blob BREP": la stringa `BREP.…​.smbh` **non esiste** in nessun file estratto (verificato con scansione byte su tutti i `.dat`).

#### `372` · `358` · `336` · `452` · `259` · `404` · `407` — root di collezione · **alta**

| typeId | n | len | stringa | refs uscenti |
|---|---:|---:|---|---|
| 265 | 1.317 | 15 | `SketchesRoot` | → 273 (1.071), 474, 272 |
| 358 | 48 | 30 | `BodiesRoot`, `mm`, `deg`, `d1`, `d2` | → 262, 256, 429 |
| 336 | 42 | 37 | `BodiesRoot` | → 296, 465, 314 |
| 372 | 12 | 30 | `ComponentsRoot`, `VisualAnalyses` | → 402, 361 |
| 452 | 6 | 32 | `ComponentsRoot` | → 474 |
| 259 | 1 | 70 | `ComponentInstancesRoot` | → 1 |
| 404 | 19 | 11 | `ComponentInstancesRoot` | → 258 (997) |
| 407 | 12 | 29 | `ComponentInstancesRoot`, `VisualAnalyses` | → 385 (339) |

Tutti seguono una delle famiglie "root" e sono i nodi di testa delle quattro collezioni del design (sketch, corpi, componenti, istanze). Le firme però **non sono uniche**: `S R B*3` (265), `S*4 B I S B` (358, 372), `S I*2 S R*2 B` (336), `S I B*3` (404), `S*3 B` (407). Il discriminante è la **stringa**: è quella a dare il nome della collezione.

#### `401` — proprietà componente · 155 ist. · len 175 modale (fino a 407) · **alta**
Payload a lunghezza variabile con le stringhe UTF-16 `'Pressed Steel Basket'`, `'Part Number'`, `'SM-P-A01-00040'` (e `'Description'`).
È la **scheda proprietà** (iProperty): coppie chiave/valore del componente, incluso il part number. La variante da 175 byte ha firma `S I*41 B*3` (tabella di 41 interi + coda).

#### `402` — istanza/nome visualizzato · 59 ist. · len 22 · **alta**
`S I*2 S B*2` — stringhe `'Basket - Part v4'`, `'WorkingModelPlaceholderRoot'`, GUID di documento.
Nome dell'occorrenza e riferimento al documento sorgente.

#### `403` — tabella `pt_tag` · 504 ist. · len 158 · **alta**
`S I*2 B*4 I B*20 I B I S*2 I B F*2 S*4 I S*2 B F I*2 S*2 R B*3` — contiene `'pt_tag'` e `'IntrinsicMetaTypeuint64'`.
Tabella dei tag dei punti (mappa punto → id intrinseco). Punta a `415` (376) e `465` (248).

#### `464` — ricette di geometria · 175 ist. · len 194 · **alta**
Stringhe `'face_recipe_data'`, `'edge_recipe_data'`, `'body_recipe_data'`.
Descrive **come ricostruire** facce/spigoli/corpi (ricetta procedurale, non BREP).

#### `328` — `body_recipe_data` · 345 ist. · len 540 · **alta**
`S I*6 (S I B I*3)*` — blocchi ripetuti di 4 campi: ricetta per corpo. Punta a `298` (65) e `466` (61).

#### `325` — `NamedTrackedEntitySet` · 162 ist. · len 18 · **alta**
`S*2 R B*2` — set di entità tracciate con nome; → `361` (124), `344`.

#### `454` — `EdgeStartVertexProgenitor` · 159 ist. · len 18 · **alta**
`S I S B*2` con `'StrongRefMetaType'`. Catena di derivazione spigolo→vertice.

#### `440` — `ProgenitorIdentifier` · 163 ist. · len 18 · **alta**
`S I S B*2` con GUID maiuscoli (`CE2913AA-…`, `E03784ED-…`). Identificatore del progenitore (tracciamento modifiche).

#### `298` / `286` — tabella di configurazione · 454 / 170 ist. · len 62 · **alta**
`S*2 I R B*7 I R B*5 I S B*2`, contiene `'DesignConfigurationTableSerializerTrigger'`.
Punta a **`258` con 1.513 archi** → è il nodo che *elenca* i `EntityGenesis`.

#### `416` — `EntityGenesis` · 498 ist. · len 33 · **alta**
`S I*2 S I S B` con `'EntityGenesis'`, `'IntrinsicMetaTypeuint64'`, valori come `'93 deg'`.
Dati di nascita dell'entità (chi l'ha creata, con che parametri).

#### `473` — componente di libreria · 9 ist. · len 2.224 · **alta**
`S I*2 B*9 I B*18 I S*2 (I B*184 F B*1397)*` — `'Part Number'`, `'Tapping Screw BS EN ISO 14585 - ST2.9 x 19 - C'`, `'componentData'`.
È un **componente standard** (vite) incorporato: payload enorme perché contiene i dati parametrici della libreria.

#### `429` — binding materiale · 17 ist. · len 939 · **alta**
Stringhe `'PrismMaterial-018_physmat_aspects:Prism-256'`, `'C1EEA57C-3F56-45FC-B8CB-A9EC46A9994C'`.
**Ponte fra design e `.protein`**: gli aspect id qui elencati sono esattamente quelli di `protein_props.json` (§8.3 della specifica `.f3d`).

#### `294` / `311` — libreria componenti PCB · 926 / 132 ist. · len 410 · **alta**
`S I*99 R B*2` — 99 interi + nomi tipo `'highlite-rcl||0806||'`, `'rcl|334|C0805|23124|23617'`, `'DC_LOAD_AU|220454|PTV09A-X|220473|220530'`.
Tabella di libreria elettronica (footprint, codici produttore). → `394` (918 archi).

#### `303` / `345` / `346` — sketch PCB · 35 / 262 / 11 ist. · **alta**
Stringhe `'Silkscreen'`, `'Pad'`, `'Text'`, `'BodySketch'`, `'TopGapSketch'`, `'Silkscreen Top'`, `'Silkscreen Bottom'`, `'Slide7'`.
Layer e sketch del documento PCB.

#### `439` / `426` — `PCBHole` · 636 / 6 ist. · **alta**
`S*7 B I S B I S I S I B*2` — fori della scheda con GUID.

#### `449` / `453` — feature `Fillet` · 397 / 31 ist. · **alta**
`S B I*2 S I S R B*3` — raccordo, con riferimento alla feature padre.

#### `400` / `410` — metadati di feature · 101 / 11 ist. · **alta**
Stringhe `'DcChamferFeatureMetaType'`, `'DcCombineFeatureMetaType'`, `'DcBaseFeatureMetaType'`, `'DcDeleteBodyMetaType'`, `'Chamfer'`.
Registro dei tipi di feature del kernel (design context). → `345` (72).

#### `327` — `arrangementsContainer` · 242 ist. · len 66 · **alta**
`S R I*3 S*2 I*2 R S*3 B*2` — contenitore delle configurazioni/arrangiamenti; → `298` (498).

### 4.2 Design — classi localizzate ma non nominate

| typeId | n | len | Famiglia | Nota |
|---|---:|---:|---|---|
| 264 | 1.577 | 63 | D03 | contenitore con nomi + 1 rif; → 263/318 |
| 276 | 1.115 | 43 | D04 | foglia con 4 stringhe; → 265 (2.485) |
| 277 | 25 | 37 | — | `S I*2 S R*2 B`; → 265 (2.571) |
| 267 | 116 | 344 | — | `crv_primary_id`, `crv_secondary_id` → mappe curve |
| 331 / 314 / 316 / 412 | 225/186/120/57 | — | — | mappe id curva/edge |
| 368 | 11 | 12 | — | `S*2 B*4`, tabella metadati intrinseci |
| 342 / 422 | 197/285 | 44 | D14 | nodo a 3 interi |
| 394 | 376 | 654 | D19 | tabella a 6 blocchi (indice) |
| 390 | 576 | 86 | D10 | nodo con 2 rif |
| 371 | 309 | 54 | — | nodo con 3 stringhe |
| 384 | 57 | 31 | — | nomi numerici `5…11` |
| 476 | 314 | 89 | — | `S I*2 S I B F R I B I S I R S R B*3`; → 265 (300) |

### 4.3 ACT — attributi per oggetto

| typeId | n | len | Lettura | Conf. |
|---|---:|---:|---|---|
| **260** | 3 | 1.512 | `ACTTable`: intestazione + elenco `1_<id>` → rif a record `256` (**134 archi**) | alta |
| **261** | 1 | 2.433 | `ACTTable` variante con GUID di tabella (`644c0da0-…`) → `258` (14) | alta |
| **256** | 277 | 374 | set attributi: 5 coppie **chiave ASCII → GUID UTF-16** | alta |
| **258** | 58 | 558 | come 256, con 4 coppie (override) | alta |

Struttura decodificata di 256 (esempio reale, objId 1):

```
str ''                       intestazione
... 19 interi ...             tabella dei campi presenti
str 'Geometry'          str16 '3656814e-87fe-451a-81e5-fedfc2dc348e'
str 'PhysicalMaterial'  str16 '047411dc-3db5-4025-b66e-c1abf58d0ff9'
str 'Properties'        str16 'b497785a-1a99-4997-942b-1554caca4dba'
str 'StructureChange'   str16 'a980f358-9465-4b94-a107-2fa05730ebf8'
str 'Transform'         str16 '047411dc-3db5-4025-b66e-c1abf58d0ff9'
```

Le cinque chiavi sono **costanti** in tutte le righe; cambiano solo i GUID di valore.
Osservazione: nella riga 2 quattro chiavi su cinque condividono lo stesso GUID (`90a5e15b-…`) — quindi il GUID **non** è un id per-riga ma un **identificatore di risorsa condivisa** (lo stesso valore su più chiavi indica che puntano alla stessa risorsa).

> **Nota (correzione).** Questi GUID **non** coincidono con gli `aspect_guid` dei `.protein` (verificato: 0 corrispondenze su `protein_props.json`). Sono riferimenti **interni all'ACT segment**; il legame con il materiale va stabilito per nome/classificazione, non per id.

### 4.4 Browser — albero

| typeId | n | len | Nome dedotto | Conf. |
|---|---:|---:|---|---|
| 269 | 17 | 465 | elenco root del browser (contiene GUID di entry) | alta |
| 271 | 2 | 1.542 | `PersistBrowserRootId` + entry (RigidGroups) | alta |
| 282 | 1 | 1.100 | `PersistBrowserRootId` (root completo) | alta |
| 285 | 3 | 92 | `PersistBrowserRootId` | alta |
| 274 | 2 | 25 | `PersistBrowserRootId` (forma minima) | media |
| **262** | 2 | 153 | `JointsBrowserEntry__<guid>_1_12` | alta |
| **278** | 2 | 168 | `Ns::Comp::ConstraintsBrowserEntry__…` | alta |
| **284** | 2 | 167 | `TangentRelationshipsBrowserEntry__…` | alta |
| **293** | 2 | 168 | `Ns::Comp::RigidGroupsBrowserEntry__…` | alta |
| 256, 260, 261, 266, 267, 268, 270, 275, 276, 277, 279, 280, 281, 283, 286, 287, 289, 290, 291, 294, 295 | 1–2 | 92 | `BrowserEntry` (famiglia B01, 21 alias) | media |
| 264, 272 | 2 | 103 | variante con 1 rif (famiglia B04) | bassa |
| 265, 288 | 2/**1** | 87 | variante con 3 stringhe (B05) | bassa |
| 292 | 2 | 214 | Constraints con payload binario `B*75` (B09) | bassa |

Il formato del nome `…BrowserEntry__<guid>_1_12` è **strutturato**: `classe__<persistId>_<major>_<minor>`. Utile come chiave di riconoscimento.

### 4.5 Collegamento ai blob e agli asset

| Bersaglio | Riferimento nel grafo | Verificato |
|---|---|---|
| `.protein` (materiali) | sì — `466` contiene il **nome file** `ProteinAsset.<guid>.protein`; `429` contiene gli **aspect id** | ✅ |
| `Breps.BlobParts/*.smb(h)` | **no** — i GUID dei blob non compaiono in nessun `.dat` (testo o binario, LE/BE) | ❌ nessun riferimento esplicito |
| `TSplines.BlobParts/*.tsm` | non rilevato (solo documenti generative) | — |
| `Images` / `Previews` | non rilevato | — |

Il caso `.protein` è quindi l'unico **risolvibile staticamente**: nome file nel payload → file nella cartella.
Per il BREP l'associazione è implicita e va ricostruita per ordine o per confronto geometrico.

---

## 5. Grafo classi → classi

`data/class_graph.csv` contiene **1.565 archi** `segment,src_type_id,dst_type_id,edges`.
Archi principali (Design):

| src | dst | archi | Interpretazione |
|---|---|---:|---|
| 277 | 265 | 2.571 | contenitore → `SketchesRoot` |
| 276 | 265 | 2.485 | foglia → `SketchesRoot` |
| 298 | 258 | 1.513 | config table → `EntityGenesis` |
| 404 | 258 | 997 | istanze → `EntityGenesis` |
| 333 | 264 | 975 | foglia → contenitore |
| 265 | 273 | 1.071 | `SketchesRoot` → sketch |
| 294 | 394 | 918 | libreria PCB → tabella indice |
| 297 | 465 | 704 | nodo asset → ProteinAssetManager |
| 267 | 256 | 659 | mappe curve → nodo con 2 interi |
| 394 | 265 | 524 | tabella → `SketchesRoot` |
| 327 | 298 | 498 | `arrangementsContainer` → config table |
| 322 | 394 | 416 | → indice |
| 390 | 415 | 416 | → `RemoveBody-…` |
| 403 | 415 | 359 | `pt_tag` → geometria |
| 297 | 466 | 362 | → `ProteinAssetManager` |
| 416 | 466 | 1 | `EntityGenesis` → protein manager |

Il grafo **non è un albero**: 174 delle 221 classi Design stanno in **un'unica componente fortemente connessa** (e 17 delle 35 Browser in un'altra). I riferimenti sono quindi **mutui** (padre↔figlio) e la direzione `kind=1` va letta come gerarchia *logica*, non come ordinamento topologico. Conseguenza pratica: un parser non può ordinare i record per dipendenza; deve costruire l'indice `objId → record` in due passate.

---

## 6. Copertura

| Segmento | Classi | Record | Nominate (stringhe parlanti) | Strutturate (firma ≥ 60 %) | Variabili / binarie |
|---|---:|---:|---:|---:|---:|
| Design | 221 | 29.745 | 136 | 41 | 44 |
| ACT | 4 | 339 | 4 | 0 | 0 |
| Browser | 35 | 77 | 11 | 17 | 7 |
| **Totale** | **260** | **30.161** | **151** | **58** | **51** |

"Nominate" = il nome della classe compare in una stringa del payload (es. `SketchesRoot`, `PCBHole`).
"Strutturate" = nessuna stringa parlante, ma la firma copre ≥ 60 % delle istanze → parser possibile, nome no.
"Variabili" = payload a lunghezza libera o quasi tutto binario (14 classi hanno una sola istanza).

---

## 7. File e riproduzione

| File | Contenuto |
|---|---|
| `data/class_layouts.json` | 260 schede: `segment`, `type_id`, istanze, lunghezze (modale/range), firma, quota di istanze con quella firma, stringhe chiave |
| `data/class_families.json` | 173 famiglie: `family`, `skeleton`, `type_ids`, `classes`, `records`, lunghezze modali, stringhe campione |
| `data/class_graph.csv` | 1.565 archi classe→classe |
| `scripts/f3d_tokenize.py` | tokenizzatore + `skeleton()`; usabile come modulo o CLI |

```powershell
& "<Fusion>\Python\python.exe" scripts\f3d_tokenize.py `
    "<estratto>\FusionAssetName[Active]\FusionACTSegmentType1\BulkStream.dat" 256 60
```

---

## 8. Limiti dichiarati

1. **Nomi delle 109 classi residue** (58 strutturate + 51 variabili) — non presenti nei payload; richiedono il registro runtime o i PDB. La firma strutturale è comunque sufficiente per un parser *strutturale*.
2. **Tratti bit-packed** — booleani compattati e interi a larghezza variabile: gli offset byte-aligned sono approssimati. Per un parser esatto serve la *schema* di serializzazione (non su disco).
3. **Significato dei `kind`** — la codifica `(objId<<8)|kind` è verificata; il significato dei singoli `kind` (0…7, 255) è **inferito** dalla direzione del grafo, non documentato.
4. **Alias nel Browser** — 21 `typeId` condividono un'unica struttura da 92 byte: non sono distinguibili per payload, solo per posizione/ruolo. La tabella nome→typeId è completa solo per i 4 nodi con nome esplicito (`262` Joints, `278` Constraints, `284` Tangent, `293` RigidGroups).
5. **Profondità del payload** — le classi grandi (`328`, `369`, `394`, `473`) contengono sotto-strutture ripetute non ancora modellate come record annidati: la firma le appiattisce.
