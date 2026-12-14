# Specifica `.smt` — ASM Neutron Text (geometria di simulazione)

**File analizzato:** `…\W.login\Sim\ed7648caa4139ea8c7ceb73036872e36\scalaris\b8478ea7-e1e3-54b9-9efe-3f17fe641aad.file.smt`
**Dimensione:** 6.184.304 byte · 97.909 righe
**SHA-256:** `55B8C243281622C36B32C926B493EF062A9C115849F1A49924CEC5C28C79AB99`
**Metodo:** parsing statico del testo. Nessuna esecuzione.

---

## 1. Identificazione

Non è un formato proprietario opaco: è **ASM (Autodesk ShapeManager / Neutron) in forma testuale**, variante "SMT".

```
22900 0 2 2
16 Autodesk Neutron 20 ASM 232.5.0.65535 NT 24 Fri Oct  9 16:26:34 2026
10 9.999999999999999547e-07 1.000000000000000036e-10
asmheader $-1 -1 @13 232.5.0.65535 #
body $2 -1 $-1 $3 $-1 $-1 #
```

| Riga | Significato |
|---|---|
| 1 | `22900` conteggio dichiarato + `0 2 2` flag di formato |
| 2 | `Autodesk Neutron 20 ASM 232.5.0.65535 NT 24` + data di salvataggio |
| 3 | `10` + tolleranze (lineare 1e-6, angolare 1e-10) |

Nome del corpo (attributo `ATTRIB_XACIS_NAME`):

```
Modello di simulazione 1:1|Body_1
```

→ È il **body di simulazione** esportato dal modulo Sim (cartella `Sim\…\scalaris`), non il BREP del design.

---

## 2. Grammatica dei record

* Un record termina con `#` a fine riga.
* I record possono essere **multi-riga** quando contengono un blocco `{ … }` (curve NURBS, pcurve).
* Forma: `<tipo> $<self> <campi…> #`

```
coedge $-1 -1 $-1 $27 $28 $29 $30 reversed $11 0 $-1 #
pcurve $-1 -1 $-1 0 forward { exp_par_cur nubs 1 open 2
    … 
    } 0 0 #
```

### 2.1 Semantica dei riferimenti `$N` (verificata)

`$N` = **indice del record nel file, 0-based** (non l'id in seconda posizione).

Prova: `face` al record 7 referenzia `$10 $11 $5 $12`, che risolvono in:

```
record 10 → face      (next face)
record 11 → loop
record  5 → shell
record 12 → cone-surface
```

La catena `next face` ricostruisce esattamente le **1.363 facce** del body.

### 2.2 Layout dei campi osservati

| Entità | Campi (posizioni rilevanti) |
|---|---|
| `body` | `[3] = lump` |
| `lump` | `[5] = shell`, `[6] = body` |
| `shell` | `[5] = face` (prima faccia), `[7] = lump` |
| `face` | `[4] = next_face`, `[5] = loop`, `[6] = shell`, `[8] = surface`, poi `reversed/forward`, `single` |
| `loop` | `[4] = coedge`, `[5] = face` |
| `coedge` | `[3] = next`, `[4] = partner/tcoedge`, `[5] = prev`, `[6] = edge`, senso, `[9] = loop` |
| `edge` | `[3] = attributo`, `[4] = start_vertex`, `[5] = param`, `[6] = end_vertex`, `[7] = param`, `[8] = coedge`, `[9] = curve`, senso |
| `vertex` | `[3] = attributo`, `[4] = edge`, `[6] = point` |
| `point` | `[4..6] = x y z` (float64) |

> Il secondo token (`$N` o `$-1`) è l'**id entità** assegnato dal kernel: non coincide con l'indice di record e vale `-1` per le entità non numerate. Per navigare usare **sempre gli indici di record**.

---

## 3. Inventario del file

`35.687` record totali, `1` body.

| Entità | Conteggio |
|---|---|
| `face` | 1.363 |
| `loop` | 1.430 |
| `coedge` | 5.328 |
| `edge` | 2.664 |
| `vertex` | 1.379 |
| `point` | 2.109 |
| `lump` / `shell` / `body` | 1 / 1 / 1 |
| `pcurve` | 2.759 |
| `straight-curve` | 1.673 |
| `ellipse-curve` | 902 |
| `intcurve-curve` | 903 |
| `tcoedge-coedge` | 1.486 |
| `tedge-edge` | 743 |
| `tvertex-vertex` | 730 |

### Attributi

| Attributo | Conteggio | Funzione |
|---|---|---|
| `pid_name-sg-attrib` | 6.880 | nome persistente / pid |
| `ATTRIB_CUSTOM-attrib` | 1.938 | custom + timestamp |
| `no_merge_attribute-st-attrib` | 1.494 | impedisce il merge topologico |
| `string_attrib-name_attrib-gen-attrib` | 538 | attributi stringa (nome, SCALARIS) |
| `ATTRIB_XACIS_NAME` | 1 | nome del body |
| `ATTRIB_SCALARIS_TAG` | 537 | tag del modulo Sim (indice faccia `0…1362`) |
| `NEUTRON_Material_attrib` | 1 | GUID materiale |

---

## 4. Superfici e curve

| Superficie | Facce |
|---|---|
| `plane-surface` | 435 |
| `spline-surface` | 401 |
| `cone-surface` | 395 |
| `torus-surface` | 75 |
| `sphere-surface` | 57 |

Parametri (inizio record):

* `plane-surface`: origine (3 f64) + normale (3 f64) + direzione U (3 f64) + senso.
* `cone-surface`: centro (3) + asse (3) + vettore maggiore (3) + rapporto + seno/coseno + angoli.
* `sphere-surface`: centro (3) + asse (3) + raggi (`0.02` = raccordo R0,02).
* `torus-surface`: centro (3) + asse (3) + raggi maggiore/minore (`0.03`).
* `spline-surface`: `forward { ref N } F … F …` (NURBS razionale).
* Curve: `straight-curve` (origine + direzione + `F t0 F t1`), `ellipse-curve` (centro + assi + raggi), `intcurve-curve` (`par_int_cur` / `int_int_cur`, tag versione `23100`, `nubs`, grado, nodi).
* `pcurve`: `exp_par_cur nubs …` = curva parametrica sulla superficie (UV).

Presenza massiccia di `tcoedge/tedge/tvertex` → **topologia tollerante** tipica della geometria importata/derivata per la simulazione.

---

## 5. Metriche geometriche

Bounding box dai 2.109 `point`:

| Asse | Min | Max | Estensione |
|---|---|---|---|
| X | 3,251 | 8,200 | 4,949 |
| Y | −4,281 | −0,524 | 3,757 |
| Z | 9,704 | 11,438 | 1,735 |

Dimensione ~**4,95 × 3,76 × 1,74** (unità del modello, presumibilmente cm: oggetto di pochi cm, coerente con "bottom shaft clamp").

* Edge rettilinei: 1.673, lunghezza min 8,70 · max 439,91 · totale 42.639 unità (somma dei segmenti retti; le curve non sono incluse).
* Loop per faccia: 1.338 facce con 1 loop, 17 con 2, 4 con 3, 1 con 6, 1 con 7, 1 con 16, 1 con 17 → **67 loop interni (fori)**.
* Coedge: 5.328 semplici + 1.486 tolleranti (`tcoedge-coedge`) = 6.814; media **5,0 archi per faccia**.
  I 1.486 tcoedge sono distribuiti su 147 loop composti *solo* da topologia tollerante (nessun coedge semplice).
* Anelli: media 4,15 coedge semplici per loop (5328 / 1283 loop con coedge).

---

## 6. Attributi applicativi (Sim / scalaris)

```
ATTRIB_SCALARIS_TAG @38 3ca65d2c-a256-5d96-9532-cfb6ee119354:<indice>
```

* GUID `3ca65d2c-…` = identificativo del modello di simulazione nel file.
* Suffisso `:<n>` = indice della faccia: **537 tag, 536 distinti, range 0…1362**.
  (Il corpo ha 1.363 facce: la corrispondenza tag→faccia non è 1:1, quindi il tag va trattato come *riferimento esterno*, non come indice di faccia affidabile.)
* `NEUTRON_Material_attrib 1 @36 cec7f3ed-f364-45f2-a660-02e042826530` = GUID del materiale associato.
* `ATTRIB_CUSTOM … Timestamp_attrib_def 1 1791555522198024` = timestamp (µs) per entità.
* `generic_tag_attrib_def … -100000002 100000001` = coppie di tag topologici (progenitore/derivato).

---

## 7. Confronto con il BREP dentro `.f3d`

| | `.smb` / `.smbh` (dentro `.f3d`) | `.smt` (Sim) |
|---|---|---|
| Forma | binaria (`ASM BinaryFile4`) | **testuale** |
| Versione kernel | `ASM 227.2.0.65535 NT` | `ASM 232.5.0.65535 NT` |
| Topologia | identica concettualmente | identica, leggibile |
| Uso | geometria del design | body di simulazione (mesh/analisi) |

Conseguenza per il Team B: il `.smt` è **la rappresentazione più accessibile** della geometria ShapeManager; il parser qui descritto è riutilizzabile per qualunque `.smt`/`.sat` dello stesso kernel.

---

## 8. Artefatti

| File | Contenuto |
|---|---|
| `data/smt_faces.csv` | 1.363 facce: record, id, superficie, n° loop, coedge, tcoedge, archi totali, tag SCALARIS, senso |
| `data/smt_vertices.csv` | 2.109 punti: record, x, y, z |
| `scripts/smt_parse.py` | split record + istogrammi + bbox |
| `scripts/smt_decode.py` | topologia body→face→loop→coedge, superfici, curve |
| `scripts/smt_struct.py` | verifica semantica `$ref` + layout campi + statistiche |

Riproduzione:

```powershell
& "<Fusion>\Python\python.exe" scripts\smt_decode.py
```

---

## 9. Limiti

1. Il primo campo dell'header (`22900`) non coincide con i 35.687 record effettivi: è un conteggio del kernel (entità numerate / capacity), non il numero di righe-record.
2. Le unità non sono dichiarate esplicitamente nel file: ricavate dal contesto (modello 1:1) e dalla scala.
3. Le superfici `spline` sono state riconosciute ma non valutate (nessuna tessellazione eseguita).
