# Specifica `.f3d` — ricostruzione statica (clean room)

**Versione:** 1.1 · **Fonte:** 4 documenti reali della cache locale + 1 libreria standard + dump `.smt`
**Metodo:** solo analisi statica (lettura byte, parsing formati). Nessuna esecuzione di binari, nessun patching, nessun bypass.

---

## 1. Contenitore

| Proprietà | Valore osservato |
|---|---|
| Tipo | archivio **ZIP** |
| Compressione | **Zstandard — metodo ZIP 93** (maggioranza) + **Stored — metodo 0** |
| Compatibilità | `Expand-Archive`, .NET `ZipFile`, Explorer → **falliscono** ("metodo non supportato") |
| Strumenti | 7-Zip ≥ 22, `zstd`, oppure Python ≥ 3.14 (`compression.zstd`) |

Esempio (conteggio voci per metodo):

```
_AirFryer - Primary Assembly : {0: 18, 93: 34}
_Basket - Part               : {0: 12, 93: 13}
_InternalPCB                 : {0:  8, 93: 78}
```

---

## 2. Mappa del contenuto

```
DOCUMENTO.f3d
├── Manifest.dat                     # manifesto radice (binario, §3)
├── Properties.dat                   # uint32-len + JSON UTF-8 (§4)
├── ComponentReferenceData.json      # JSON (spesso "{}")
│
├── FusionAssetName[Active]/
│   ├── Manifest.dat                 # manifesto asset: tipo, segmenti, GUID
│   ├── Breps.BlobParts/
│   │   ├── BREP.<guid>.smbh         # header/assembly BREP
│   │   └── BREP.<guid>.smb          # corpo BREP (ASM BinaryFile4)
│   ├── FusionDesignSegmentType1/    # (o "Design1/" legacy)
│   │   ├── BulkStream.dat           # object store (§5)
│   │   └── MetaStream.dat           # grafo relazioni (§6)
│   ├── FusionACTSegmentType1/       # attributi per oggetto (§7)
│   ├── FusionBrowserSegmentType1/   # albero browser
│   ├── DesignConfigurationTable.BlobParts/*.dsgcfg[rule]   # JSON "{}"
│   ├── Images.BlobParts/*.png
│   ├── Previews/small.png
│   ├── ProteinAssets.BlobParts/*.protein   # pacchetto OPC materiali (§8)
│   └── TSplines.BlobParts/*.tsm            # solo generative (§9)
│
└── Animation/                       # solo assembly animati
    ├── AnimationDesignSegmentType1/
    ├── Previews/ · ProteinAssets.BlobParts/ · Manifest.dat
```

Varianti per tipo documento:

| Elemento | Part | Assembly | Generative | PCB |
|---|---|---|---|---|
| Facce BREP | 1 body | N componenti (XRef) | N | molti (67 body) |
| Browser segment | sì | sì (Joints/Constraints) | no | no |
| T-Splines `.tsm` | no | no | **sì** | no |
| `Animation/` | no | possibile | no | no |
| Sottotipo asset | — | — | — | `PCBAssetSubType` |
| Manifest radice | piccolo | **grande (XRef + URN)** | medio | medio |

---

## 3. `Manifest.dat` — grammatica

Sequenza di record `[uint32 LE lunghezza][payload]`:

* **ASCII** → chiavi/tag strutturali
* **UTF-16LE** → valori (nomi, GUID, path, URN)

Sequenza osservata (AirFryer, radice):

```
'3-2-0-0'                                  versione manifest
'FusionDocType' '.f3d' 'Fusion Document' 'A Fusion Document'
<GUID> <GUID>                              docId / assetRef
'Application' 'CAM' 'ParaMesh' 'SimCommon' 'SimFEACSObjects'
'SimFluidDynamics' 'SimStructuralAttributes'      namespace dei plugin
<GUID> × N
'URL' 'LineageId' 'LineageUrn' 'toDocDisplayName'
'Internal_IndirectLinkType' 'CreateCloudLink' 'linkClassification' 'OriginalDesign'
urn:adsk.<redacted>          URN cloud
'/Users/<user>'               XRef
```

Manifest dell'asset (esempio reale, 589 byte):

```
'FusionAssetName' <GUID> <GUID>
'FusionAssetType' 'Application' 'ParaMesh' 'Server' 'VolField' 'Neutron3DAssetType'
'physicalChangeGuid' <GUID>
'FusionACTSegmentType' 'FusionACTSegmentType'
'FusionDesignSegmentType' 'FusionDesignSegmentType'
'FusionBrowserSegmentType' 'FusionBrowserSegmentType'
```

> Nota: il manifest radice degli assembly incorpora path dell'autore e URN cloud → **non trasferire al Team B** (solo struttura).

---

## 4. `Properties.dat`

```
[u32 LE len][JSON UTF-8]
{"OldVersionUris":["urn:adsk.<redacted>"]}
```

---

## 5. `BulkStream.dat` — object store

### 5.1 Record

```
BulkStream := HEADER RECORD*
HEADER     := <typeId ASCII 3 cifre><u64 = 0>
RECORD     := <typeId ASCII 3 cifre><u64 objId><payload>
```

* `typeId`: intero 256–476, **namespace per segmento** (vedi §10)
* `objId`: uint64 LE, crescente, identifica l'oggetto nello stream
* `payload`: dati tipizzati concatenati:
  * stringa ASCII `[u32 len][chars]` → chiave/sezione
  * stringa UTF-16LE `[u32 len][len×2 byte]` → valore (nomi, `1_<id>`, `copia`)
  * GUID (16 byte o 36 char)
  * `u32`/`u64` → conteggi, flag, riferimenti `objId`
  * `f64` → trasformazioni, tolleranze, bbox

> Il parser deve lavorare per **scansione di ancore** (`u32=3` + 3 cifre + `u64` plausibile) perché la lunghezza del payload non è dichiarata.

### 5.2 Ancore e monotonia

```python
def scan_records(data):
    pos = 0; out = []; last = -1
    while pos + 15 <= len(data):
        L = int.from_bytes(data[pos:pos+4], 'little')
        if L == 3 and data[pos+4:pos+7].isdigit():
            oid = int.from_bytes(data[pos+7:pos+15], 'little')
            if oid < 5_000_000 and oid >= last:
                out.append((pos, data[pos+4:pos+7].decode(), oid)); last = oid
                pos += 15; continue
        pos += 1
    return out
```

### 5.3 Dimensioni reali (campione)

| Progetto / segmento | Byte | Record |
|---|---|---|
| Basket · Design | 778.057 | 4.857 |
| Basket · ACT | 12.317 | 31 |
| Basket · Browser | 4.901 | 30 |
| Totale 4 progetti (tutti i segmenti) | — | **30.161** |

Densità media Design: ~160 byte/record. I `typeId` 256/264/265/287/297/263 dominano.

---

## 6. `MetaStream.dat` — grafo delle relazioni

```
MetaStream := <SegmentType> '$'
              GUID_zero '00000000-0000-0000-0000-000000000000'
              FIRMA (16 byte costanti)
              ( TAG_CLASSE GUID_src GUID_dst )*
```

Firma costante identica nei tre segmenti:

```
D2 04 00 00 | 08 00 00 00 | 61 00 00 00 | 00 00 B4 28
```

Tag di relazione osservati: `Fusion`, `MSketch`, `Geometry`, `CommonData`, `Body`, `Component`, `Scene`, `EntityTracking`, `BrowserAddInIdentifier`, `ACT`.

Distribuzione (Basket Design, 234 archi): `Fusion` 76, `EntityTracking` 23, `CommonData` 18, `Geometry` 14, `Scene` 7, `MSketch` 6, `Body` 6, `Component` 3.

**Nessun riferimento esplicito ai blob BREP.** Verificato su tutti i 4 progetti: i GUID dei file `BREP.<guid>.smb(h)` **non compaiono** in nessun `.dat` (né come testo minuscolo/maiuscolo, né come GUID a 16 byte little-endian o big-endian), nemmeno nel `Manifest.dat`. Il collegamento fra oggetti del design e blob geometrici è quindi **implicito** (convenzione di nome / ordine di enumerazione della cartella), non un riferimento nel grafo.

Questo ha due conseguenze per il Team B: (a) non si può risalire dall'oggetto al blob leggendo lo stream; (b) per associare i due serve l'ordine di registrazione o un confronto geometrico (bbox/vertice campione).

---

## 7. `FusionACTSegmentType1` — attributi per oggetto

Segmento compatto (4 sole classi di record nel campione):

| typeId | record | contenuto |
|---|---|---|
| 260 / 261 | 3 / 1 | `ACTTable` — indice radice |
| 256 | 277 | set attributi per oggetto: `Appearance`, `Geometry`, `PhysicalMaterial`, `Properties`, `StructureChange`, `Transform` |
| 258 | 58 | variante con override (`PhysicalMaterial`, `Properties`) |

Struttura: `oggetto → {categoria: GUID}`. Le cinque categorie sono costanti (`Appearance`, `Geometry`, `PhysicalMaterial`, `Properties`, `StructureChange`, `Transform`); il GUID è un **identificatore di risorsa interno all'ACT** (non coincide con gli `aspect_guid` dei `.protein`: 0 corrispondenze verificate). Il legame col materiale va stabilito per nome/classificazione.

---

## 8. `.protein` — pacchetto OPC materiali/aspetti

ZIP annidato (metodo 8 = deflate), struttura Open Packaging Conventions:

```
[Content_Types].xml
autodesk-design-package.xml      # http://schema.autodesk.com/design-package/2009
cnx.xml                          # indice risorse
core.xml
<GUID>/
├── cnx.xml · core.xml
├── AssetData/
│   ├── AssetTableOfContents.bin       # indice: GUID, categoria, schema, tipo
│   ├── DefinitionIteratorProperties.bin  # definizioni (default dei campi)
│   ├── InstanceProperties.bin            # istanze (valori effettivi)
│   ├── StreamVersionTable
│   └── cnx.xml
├── Schemas/*.xml                      # modello dati (AssetSchema, leggibile)
└── Resources/<guid>_Post2015…/thumbnail/0/*_png
```

### 8.1 Formato dei `.bin`

Header comune:

```
88 00 00 00 | FF FF FF FF | FF FF FF FF | 00 00 00 00 | 01 00 00 00 | 80 00 01 00
u32 = 136     -1            -1            0             1             0x00010080
```

Poi: `[u32 len]['SchemaName']` + valori tipizzati. Le stringhe sono `[u32 len][chars]`, allineate a 2 byte nei blocchi di definizione.

`AssetTableOfContents.bin` = tabella lineare:

```
[u32=36]['036C1000-9E30-6102-1193-799A56EE1F7F']
[u32=10]['Structural'][00×8][u32=21]['StructuralMetalSchema']
[u32=12]['Thermal'][…]['ThermalSolidSchema']
['materialappearance']['PrismMetalSchema']
['physicalmaterial']['PhysMatSchema']
```

### 8.2 Modello `AssetSchema` (dagli XML)

Ogni schema è un `<AssetSchema>` con `UID`, `Base` (ereditarietà), `type`, poi proprietà tipizzate:
`Integer`, `Float` (+`unit`, `Bounds`), `Boolean`, `String`, `Choice`/`ChoiceValue`, `Color` (`valR/G/B/A`), `Reference`, `Uuid`, `URL`.

| Schema | Base | Proprietà chiave (id, unità, range) |
|---|---|---|
| `CommonSchema` | — | `AssetLibID`, `BaseSchema`, `ExchangeGUID`, `VersionGUID`, `category`, `keyword`, `description`, `thumbnail`, `version`, `revision` |
| `PhysMatSchema` | Common | `physmat_Type` (0 plastica … 13 calcestruzzo), `physmat_class`, `physmat_aspects` (reference multipla), `carbon_info`, label/URL/costo |
| `StructuralMetalSchema` | StructuralAdvanced | `structural_Damping_ratio` 0…2 (def. 0,06), `structural_Reduction_factor_for_shear` 1…2, `structural_Thermally_treated` |
| `ThermalSolidSchema` | ThermalCommon | `thermal_Behavior` (isotropo/ortotropo), `thermal_Thermal_conductivity_X/Y/Z` 0,001…5000 W/(m·K), `thermal_Electrical_resistivity` Ω·m, `thermal_Porosity` 0,001…1, `thermal_Reflectivity`, `thermal_Transmits_light` |
| `PrismCommonSchema` | Common | `surface_albedo` (RGBA), `surface_roughness` (def. 0,2), `surface_anisotropy`, `surface_ndf_type` (Beckmann/GGX), `surface_normal`, `surface_cutout`, `surface_rotation` |
| `PrismMetalSchema` | PrismCommon | `metal_f0` (RGBA riflettanza), `metal_f0_colorspace` |
| `GenericSchema` | RenderMaterial | ~35 proprietà render: `generic_diffuse`, `generic_glossiness`, `generic_reflection_index`, `generic_transparency`, AO, bump, refrazioni |
| `RenderMaterialSchema` | Common | `common_Tint_color`, `common_Tint_toggle`, `common_Shared_Asset` |

### 8.3 Valori reali decodificati (Basket)

Aspects trovati in `InstanceProperties.bin`:

```
StructuralMetalSchema      → <GUID>  (Damping 0,06 / shear 1,0 / non trattato)
ThermalSolidSchema         → ThermalSolid-092-2   ("Steel, sheet")
PrismMetalSchema           → Prism-256            ("Steel - satin", Metal/Steel)
PhysMatSchema              → PrismMaterial-018    ("Steel, mill finish")
GenericSchema              → CBF2EEAB-…_Post2015  (aspetto render)
Classification             → "Autodesk.Material Classifications.Metal.Ferrous.Carbon Steel"
```

Colori memorizzati come stringhe esadecimali (`'333333'`, `'ffffff'`).

---

## 9. `.tsm` (T-Splines) — formato testo

```
#TS0200

degree 3
cap-type G1CAPS
star-smoothness 0
units 1 meters
end-conditions SUBD_CREASES
star-knot-rule NURCCS
f 0
… vertici / facce / knot vector
```

È il formato **più semplice da reimplementare** (testo, semantica dichiarativa).

---

## 10. Dizionario `typeId` → classe

### 10.1 Stato reale (onesto)

* Nei 4 progetti: **221 typeId distinti nel Design, 4 nell'ACT, 35 nel Browser** (260 combinazioni segmento+id).
* I typeId sono **id di registrazione per segmento**, non globali: `260` = `ACTTable` nell'ACT, ma `260` = record `EntityGenesis` nel Design.
* **Non esiste alcuna tabella numerica nei file**: verificato scansionando 3.506 file dati (json/xml/dat/bin/schema) e 129 binari della build → 0 hit.
* I nomi classe esistono nei moduli come RTTI C++: estratte **1.712 classi** (`data/ns_class_catalog.json`), distribuite su `ASMInterface` 491, `Comp` 136, `Geometry` 119, `EntityTracking` 70, `CommonData` 41, `Scene` 35, `ACT` 3, ecc.

→ Il **nome** definitivo di ogni classe richiede il registro a runtime (non presente su disco). La **struttura** dei payload invece è ricostruibile staticamente: la mappatura completa (260 classi, 173 famiglie di firma, 1.565 archi classe→classe, codifica dei riferimenti `(objId<<8)|kind`) è in **`SPECIFICA_CLASSI.md`** con artefatti in `data/class_layouts.json`, `data/class_families.json`, `data/class_graph.csv`.

Quanto segue è il **dizionario operativo ricostruito per evidenza**, con livello di confidenza (sintesi di `SPECIFICA_CLASSI.md` §4).

### 10.2 Design — `FusionDesignSegmentType1`

| typeId | record | evidenza nel payload | interpretazione | conf. |
|---|---|---|---|---|
| 460 | 25 | `'AssetSettings'` | AssetSettings (`CommonDataAssetSettings`) | alta |
| 466 | 25 | `'ProteinAssetManager'` | ProteinAssetManager | alta |
| 372 | — | `'ComponentsRoot'` ×2 | ComponentsRoot | alta |
| 467 | 10 | nessuna stringa; catena di rif. `kind=1` | nodo di collegamento geometrico (non nominato) | bassa |
| 403 | 504 | `'pt_tag'` ×496 | tabella tag punti | alta |
| 464 | 175 | `'face_recipe_data'` | ricetta faccia | alta |
| 328 | 345 | `'body_recipe_data'` | ricetta body | alta |
| 265 | 1.317 | `'SketchesRoot'` | SketchesRoot | alta |
| 358 / 336 | — | `'BodiesRoot'` | BodiesRoot | alta |
| 325 | 162 | `'NamedTrackedEntitySet'` | set entità tracciate | alta |
| 401 | 155 | `Description`, `Part Number` | proprietà componente | media |
| 402 | 59 | `'Basket - Part v4'`, GUID documento | nome visualizzato / istanza | alta |
| 368 | 1 | `'crv_tag_id_idx'`, `'IntrinsicMetaTypeuint64'` | tabella metadati intrinseci | media |
| 331 / 314 / 316 / 412 | 225/186/120/57 | `'crv_tag_id_idx'`, `'crv_primary_id'` | mappe id curve/edge | media |
| 258/260/345/448/400/432/433 | 655/…/88 | `'EntityGenesis'` | dati genesis entità (EntityTracking) | media |
| 283/295/321/306/318/398 | — | `Length`, `Mass`, `Time`, `ModelingLength` | unit system / unità di modellazione | media |
| 440 | 163 | `'ProgenitorIdentifier'` | identificatore progenitore | media |
| 454 | 159 | `'EdgeStartVertexProgenitor'`, `'EdgeEndVertexProgenitor'`, `'StrongRefMetaType'` | progenitore edge/vertex | alta |
| 421 | 53 | `'AssetSettings'` | variante AssetSettings | media |
| 379 / 313 | 49 / 40 | `'ComponentsRoot'` / `'ProteinAssetManager'` | varianti root/manager | bassa |

### 10.3 ACT — `FusionACTSegmentType1`

| typeId | record | evidenza | interpretazione | conf. |
|---|---|---|---|---|
| 260 / 261 | 4 | `'ACTTable'` + elenco aspetti | ACTTable (radice) | alta |
| 256 | 277 | `Appearance/Geometry/PhysicalMaterial/Properties/StructureChange/Transform` | set attributi per oggetto | alta |
| 258 | 58 | idem, con `PhysicalMaterial`+`Properties` | override/variante | media |

### 10.4 Browser — `FusionBrowserSegmentType1`

| typeId | evidenza | interpretazione | conf. |
|---|---|---|---|
| 282 | `'PersistBrowserRootId'` + elenco entry | BrowserRoot | alta |
| 285 | `'PersistBrowserRootId'` | nodo root persistito | alta |
| 271 / 274 | `'PersistBrowserRootId'` + nomi entry | contenitori di entry | media |
| 262/278/292/293/… | `'…BrowserEntry__<guid>_1_12'` | nodi: Constraints, Joints, RigidGroups, Relationships, TangentRelationships | alta |

### 10.5 Classi C++ disponibili (estratto utile)

```
CommonData: CommonDataAssetSettings, CommonBaseRootCollection, CommonDataEIPUtil …
Comp:       ComponentsRoot, ComponentInstancesRoot, BodiesRoot, SketchesRoot,
            BodyBrowserEntry, AssyConstraints, JointsBrowserEntry …
Geometry:   Cone3D, EllipticCone3D, CircArc3D, EllipticArc3D, CoordinateSystem …
Browser:    PersistBrowserRoot, ComponentBrowserRoot, IBrowserRoots …
EntityTracking: TrackedEntitiesRoot, EntityGenesis …
```

Elenco completo: `data/ns_class_catalog.json` (1.712 nomi, per namespace).

---

## 11. Geometria

| Formato | Magic / header | Natura |
|---|---|---|
| `.smb` / `.smbh` | `ASM BinaryFile4` — `ASM 227.2.0.65535 NT` | binario chiuso ShapeManager |
| `.smt` | `22900 0 2 2` + `Autodesk Neutron 20 ASM 232.5.0.65535 NT` | **testo** ShapeManager (vedi `SPECIFICA_SMT.md`) |

Topologia (entrambi): `body → lump → shell → face → loop → coedge → edge → vertex → point`; superfici `plane/cone/cylinder/sphere/torus/spline`; curve `straight/ellipse/intcurve/pcurve`; trasformazioni 4×4 float64.

Per interoperabilità: **export STEP/IGES/SAT**, non parsing nativo del BREP binario.

---

## 12. Dump prodotti (`data/`)

| File | Contenuto | Righe |
|---|---|---|
| `bulk_records.jsonl` | 1 riga per record: `project, segment, offset, type_id, obj_id, payload_len, strings[], guids[], doubles[], head_hex` | 30.161 |
| `typeid_profile.csv` | per `segment`+`type_id`: conteggi, lunghezze payload, GUID, stringhe top | 260 |
| `protein_props.json` | per `.protein`: aspects (schema, GUID, nome, campi) | 4 pacchetti |
| `ns_class_catalog.json` | 1.712 classi C++ per namespace | — |
| `smt_faces.csv` · `smt_vertices.csv` | facce e vertici del modello di simulazione | 1.363 · 2.109 |
| `class_layouts.json` | scheda per classe: istanze, lunghezze, firma, stringhe chiave (`SPECIFICA_CLASSI.md`) | 260 |
| `class_families.json` | famiglie di firma strutturale | 173 |
| `class_graph.csv` | archi classe→classe ricostruiti dai riferimenti | 1.565 |

Rigenerazione: `scripts/f3d_export_dump.py` (richiede Python 3.14 con `compression.zstd`); per le classi `scripts/f3d_class_map.py`.

---

## 13. Punti aperti

1. **Nome definitivo delle classi** — 151 classi su 260 hanno il nome dedotto da stringhe nel payload; le altre 109 hanno struttura nota ma nome ignoto (serve il registro runtime). Dettaglio in `SPECIFICA_CLASSI.md` §6.
2. **Layout dei payload: tratti bit-packed** — la firma strutturale per classe è ricostruita (260 schede), ma la coda di molti payload usa interi a larghezza variabile e booleani compattati: gli offset byte-aligned sono approssimati.
3. **Codifica `f64`** — molti valori cluster a 131072 (2¹⁷) e multipli: probabile quantizzazione; va validata contro un export STEP.
4. **`.bin` di `AssetData`** — il TLV è ricostruito per l'80%; restano blocchi binari (flag/double) senza prefisso di lunghezza.
5. **BREP binario** — non parsato (formato chiuso); disponibile la variante testuale `.smt` per la geometria di simulazione.
