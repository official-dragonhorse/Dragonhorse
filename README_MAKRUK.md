# Dragonhorse NNUE (หมากรุกไทย)

**Dragonhorse NNUE** คือ engine หมากรุกไทยที่ดัดแปลงจาก **Stockfish 19** โดย the Stockfish developers
(ดู [`AUTHORS`](AUTHORS)) เผยแพร่ภายใต้ GPL v3 ([`Copying.txt`](Copying.txt))
ชื่อ repo ยังเป็น Makruk-Stockfish

*Dragonhorse NNUE is a modified version of Stockfish 19 (changes made in 2026): Makruk rules including the
counting rules, search adjustments, a Makruk NNUE, and the `CountingMode` option. See "สิ่งที่แก้ใน engine".*

**Stockfish 19** ที่ดัดแปลงให้เล่น **หมากรุกไทย (Makruk)** ทั้งกติกา การค้นหา และ NNUE ครบชุดสถาปัตยกรรม SF19
(HalfKAv2_hm + FullThreats + PP_3Wide) พร้อม network ที่เทรนแล้วฝังอยู่ใน binary

*Stockfish 19 adapted to Makruk (Thai chess): rules, search and a full SF19-style NNUE with an embedded network.
The network is trained with the companion trainer repository, Makruk-nnue-pytorch.*

## โครงสร้าง (สอง repository)

| repository | เนื้อหา |
|---|---|
| **Makruk-Stockfish** (repo นี้) | engine C++, network ที่ฝัง, ชุดทดสอบกติกา และสคริปต์แข่ง |
| **Makruk-nnue-pytorch** | trainer (PyTorch), เครื่องมือข้อมูล, สคริปต์วนรอบเทรน และสคริปต์สำหรับ RunPod |

สคริปต์ของ trainer ถือว่าสอง repo อยู่ในโฟลเดอร์เดียวกัน (workspace) ส่วนข้อมูลและผลที่สร้างขึ้นไม่อยู่ใน git:

```
makruk-sf/                  workspace (ไม่ใช่ repo)
├── Makruk-Stockfish/       repo engine
├── Makruk-nnue-pytorch/    repo trainer
├── data/ nets/ runs/ logs/ ข้อมูล self-play, network ที่ export, checkpoint, log
└── external/               (ไม่บังคับ) Fairy-Stockfish สำหรับเทียบความแข็ง
```

## กติกาที่ใช้

| หัวข้อ | กติกา |
|---|---|
| ตั้งหมาก | `rnsmksnr/8/pppppppp/8/8/PPPPPPPP/8/RNSKMSNR w - - 0 1` ขุนขาว d1 เม็ดขาว e1 / ขุนดำ e8 เม็ดดำ d8 เบี้ยแถว 3 และ 6 |
| ตัวอักษร FEN | K=ขุน M=เม็ด S=โคน N=ม้า R=เรือ P=เบี้ย (แบบ Fairy-Stockfish; ตัวเล็ก = ฝ่ายดำ) |
| การเดิน | ขุน 1 ช่องรอบตัว · เม็ด ทแยง 1 ช่อง · โคน ทแยง 1 ช่อง หรือตรงไปข้างหน้า 1 ช่อง · ม้า แบบหมากรุกสากล · เรือ แนวตรงไม่จำกัด · เบี้ย เดินหน้า 1 ช่อง กินทแยงหน้า |
| ไม่มี | เบี้ยเดิน 2 ช่อง, en passant, การเข้าป้อม |
| เบี้ยหงาย | เบี้ยถึงแถวที่ 6 ของฝ่ายตน หงายเป็นเม็ดทันที (บังคับ) · UCI เขียน `e5e6m` (รับ `e5e6` หรือ `e5e6q` ด้วย) |
| อับ | เสมอ |
| ซ้ำ 3 ครั้ง | เสมอ |
| ขุนเปล่า vs ขุนเปล่า | เสมอ |
| ไม่มีกฎ 50 ตา | ใช้กฎการนับแทน |
| **นับศักดิ์กระดาน** | เมื่อไม่มีเบี้ยคว่ำเหลือบนกระดาน ฝ่ายที่หมากน้อยกว่านับตาเดินของตนเอง 1 → 64 |
| **นับศักดิ์หมาก** | เมื่อฝ่ายหนึ่งเหลือขุนตัวเดียว (และไม่มีเบี้ยคว่ำ) เริ่มนับจาก จำนวนหมากบนกระดาน + 1 ไปถึง: เรือ 2 = 8, เรือ 1 = 16, โคน 2 = 22, ม้า 2 = 32, โคน 1 = 44, ม้า 1 หรือ มีแต่เม็ด = 64 |
| การนับ | อัตโนมัติ (ค่าเริ่มต้น ดู `CountingMode`) · โคน 1 + ม้า 2 ใช้ลิมิตของม้า 2 (32) · ถ้าจำนวนหมาก + 1 เกินลิมิตแล้ว เสมอทันที · หลังฝ่ายนับนับครบ ฝ่ายได้เปรียบยังเดินได้อีก 1 ตาเพื่อรุกจน ถ้าไม่จน = เสมอ · การนับกระดานไม่เริ่มใหม่เมื่อมีการกิน · เปลี่ยนเป็นนับศักดิ์หมากเมื่อเหลือขุนตัวเดียว |

ระหว่างนับ คำสั่ง `d` จะแสดง เช่น `Counting: pieces' honour, counted by black, count 5 of 16`
และช่อง halfmove ใน FEN จะเก็บค่า "counting ply" (แบบ Fairy-Stockfish) เพื่อให้ `position fen ...` ต่อการนับได้ถูกต้อง

## Build

```bash
cd src
make -j profile-build ARCH=apple-silicon      # Mac (Apple Silicon)
make -j profile-build ARCH=native             # Linux / x86-64 (หรือ ARCH=x86-64-avx2)
```

network `src/nn-4356eed50219.nnue` (ชื่อตรงกับ `EvalFileDefaultName` ใน `src/evaluate.h`) จะถูกฝังเข้า binary
อัตโนมัติ ถ้าไม่มีไฟล์นี้ engine จะใช้ **handcrafted evaluation** แทน หรือกำหนด network เองได้ด้วย
`setoption name EvalFile value /path/net.nnue`

ใช้กับ GUI แบบ UCI ได้ทันที (ชื่อ `Dragonhorse NNUE`, มี option `UCI_Variant = makruk`)
คะแนน `cp` = ร้อยเท่าของเบี้ย 1 ตัว

### CountingMode (ใครเป็นคนเริ่มนับ)

`setoption name CountingMode value auto|claim` (ค่าเริ่มต้น `auto`) ตั้งก่อนส่ง `position`

ในโหมด `claim` ไม่มีการนับเกิดขึ้นเอง GUI แทรกคำสั่งไว้ในรายการตาเดิน โดยคำสั่งเป็นของ**ฝ่ายที่กำลังจะเดิน**

```
position startpos moves ... a1a7 countstart e7f6 a7d7 countstop f6f5 ...
```

| คำ | ผล | ใช้ได้เมื่อ |
|---|---|---|
| `countstart` | เริ่มหรือเริ่มใหม่: ขุนตัวเดียว = ศักดิ์หมาก (จากจำนวนหมาก + 1) นอกนั้น = ศักดิ์กระดาน (จาก 1) | ไม่มีเบี้ยคว่ำ ฝ่ายตรงข้ามไม่ใช่ขุนตัวเดียว (ยกเว้นตนก็เหลือขุนตัวเดียว ซึ่งคือเสมออยู่แล้ว) และหมากไม่เหนือกว่า |
| `countstop` | เลิกนับ | เป็นฝ่ายที่กำลังนับ |

- นับกระดานแล้วเหลือขุนตัวเดียว: นับกระดานต่อไปจนกว่าจะส่ง `countstart` ใหม่เพื่อเปลี่ยนเป็นนับหมาก
- ฝ่ายนับไล่กินจนอีกฝ่ายเหลือขุนตัวเดียว: การนับยกเลิก
- คำสั่งที่ใช้ไม่ได้ถือเป็น error แบบเดียวกับตาเดินผิดกติกา (engine จบการทำงาน)
- การค้นหาถือสถานะการนับตามที่ได้รับ ไม่สมมติว่าฝ่ายใดจะเริ่มหรือหยุดนับในอนาคต **GUI ต้องเป็นคนตัดสินใจ
  เริ่มนับแทน engine** เมื่อ engine เป็นฝ่ายหนี
- ตำแหน่งจาก FEN เริ่มโดยยังไม่นับ
- GUI ต้องส่ง `position ... moves ...` จากต้นเกมเสมอ (ทั้งสองโหมด) เพราะ FEN ไม่เก็บประวัติการนับและการซ้ำ
  ในโหมด `auto` การตั้งจาก FEN จะคำนวณลิมิตใหม่จากหมากที่เหลืออยู่

### คำสั่งเพิ่มเติม

| คำสั่ง | ความหมาย |
|---|---|
| `gensfen games N nodes K [depth D] [random_plies R] [max_ply M] [seed S] [output F]` | self-play สร้างข้อมูลเทรน (รูปแบบ plain) ใช้กติกาครบทุกข้อตัดสินผล |
| `nnuecheck [games N] [seed S]` | เทียบค่า NNUE ที่อัปเดตแบบ incremental กับคำนวณใหม่ทั้งหมด |
| `d` | แสดงกระดาน + สถานะการนับ |
| `go perft N` | นับจำนวนตาเดิน |

## Network

### ปัจจุบัน: `nn-4356eed50219.nnue` (ฝังอยู่ใน binary)

- โครง: ชั้นแรก (L1) 512, layer stacks 8 ชุด
- ข้อมูล: ประมาณ 500M ตำแหน่ง (ราว 200M จากครู Fairy-Stockfish + ราว 300M จาก self-play)
- เทรน: ใหม่จากศูนย์ 600 epoch × 33.3M ตำแหน่ง
- เทียบกับ net 500M รุ่น L1=1024 (`nn-078d6c0ab7a6`) ชุดละ 1,000 เกม:
  20,000 nodes/ตา +213 =667 −120 (**+32 Elo**, 95% +20..+45) · 100 ms/ตา +275 =655 −70 (**+72 Elo**, 95% +60..+85)
- ค่าคงที่ของการค้นหา 46 ตัวจูนด้วย SPSA (100,000 คู่เกม): เทียบค่าเดิม +18 Elo ที่ 100 ms/ตา และ +5 Elo ที่ 400 ms/ตา
- bench (`bench 16 1 13`): 225280 nodes, ~2.96M nodes/s ต่อ thread (Apple M5); perft 5 = 6223994; `nnuecheck` 0 mismatches

### รุ่นก่อน: `nn-544da3f84316.nnue` (v2)

- self-play 99.76M ตำแหน่งด้วย net v1 + 10.08M ตำแหน่งรุ่นแรก, เทรน 200 epoch × 20M, λ = 0.8
- v2 vs v1: +297 =90 −13 (85.5%, ≈ +308 Elo) 400 เกม ที่ 20,000 nodes/ตา

### รุ่นก่อน: `nn-6025e95fd9fe.nnue` (v1)

- self-play 10.08M ตำแหน่งด้วย handcrafted eval, เทรน 8 epoch × 5M บน Mac M5 (MPS)
- v1 vs handcrafted eval: +75 =17 −8 (83.5%, ≈ +280 Elo)

### เทียบกับ Fairy-Stockfish (ผลเก่าของ net v2 ไม่ใช่รุ่นปัจจุบัน)

Fairy-Stockfish (commit 4e3d014) + net `makruk-a8c621e24a8c.nnue` จาก <https://fairy-stockfish.github.io/nnue/>,
200 เกมต่อแบบ, Threads 1, ผู้ตัดสิน Python อิสระ (`tests/match_fairy.sh`):

| เงื่อนไข | Makruk-SF v2 vs Fairy-SF | Elo (95%) |
|---|---|---|
| 20,000 nodes/ตา | +19 =79 −102 (29.2%) | −153 (−194..−117) |
| 100 ms/ตา | +15 =106 −79 (34.0%) | −115 (−149..−84) |

ตอนนั้นความเร็วใกล้กัน (ของเรา ~1.9M nps, Fairy-SF ~1.6M nps) ช่องว่างหลักอยู่ที่คุณภาพ network

## สิ่งที่แก้ใน engine (สรุป)

- `types.h` ค่าหมาก: เบี้ย 208, เม็ด 430, โคน 640, ม้า 700, เรือ 1120 (หน่วยภายใน) ใช้ช่องชนิดหมากเดิม
  (PAWN=เบี้ย, KNIGHT=ม้า, BISHOP=โคน, ROOK=เรือ, QUEEN=เม็ด, KING=ขุน)
- `attacks.h/.cpp` ตารางการเดินโคน (ขึ้นกับสี) เม็ด และเรือ (slider ตัวเดียว)
- `movegen.cpp` เบี้ยเดิน 1 ช่อง หงายแถว 6 เป็นเม็ดเท่านั้น ไม่มี castling/e.p.
- `position.cpp` FEN, การรุก, pin เฉพาะเรือ, SEE ตามลำดับค่าหมากไทย, กฎการนับ (`update_counting`), เสมอ (`is_draw`),
  การอัปเดต threat features แบบ incremental (มีแค่เรือที่ถูกบัง/เปิดทาง)
- `evaluate.cpp` handcrafted eval สำหรับ bootstrap + ลดคะแนนเมื่อการนับใกล้หมด; ใช้ handcrafted เมื่อไม่มี network
- NNUE features: `FullThreats` เขียนใหม่ (34,944 features: ทุกตัวที่ไม่ใช่ขุนคุกคามทุกตัวที่ไม่ใช่ขุน ยกเว้นเบี้ย-เบี้ย),
  `PP_3Wide` และ `HalfKAv2_hm` ใช้ layout เดิม hash ใหม่
- `uci.cpp` คำสั่ง `gensfen` และ `nnuecheck`, รูปแบบตาเดินหงายเบี้ย `m`
- ปิด Syzygy tablebases (เป็นของหมากรุกสากล); `scripts/net.sh` ไม่ดาวน์โหลด network ของหมากรุกสากล

## ทดสอบ

| สคริปต์ | ใช้ทำอะไร |
|---|---|
| `tests/makruk_ref.py` | ตัวสร้างตาเดิน + กติกาการนับแบบ Python อิสระ (`python3 tests/makruk_ref.py perft 4`) |
| `tests/counting_check.py` | เทียบสถานะการนับของ engine กับ `makruk_ref.py` ทีละตำแหน่ง (`ENGINE 300 auto` หรือ `claim`) |
| `tests/counting_edge.py` | กรณีขอบของการนับและ `CountingMode` เทียบกับค่าที่กำหนดไว้ (`python3 tests/counting_edge.py src/stockfish`) |
| `tests/makruk_match.py` | แข่ง engine สองตัว โดย `makruk_ref.py` ตรวจทุกตาเดินและตัดสินผล |
| `tests/match_fairy.sh` | แข่งกับ Fairy-Stockfish (`bash tests/match_fairy.sh 200 "movetime 100"`; ดูวิธีเตรียม Fairy-SF ที่หัวไฟล์) |

ผลการตรวจสอบที่ทำแล้ว:

| ทดสอบ | ผล |
|---|---|
| perft จากตำแหน่งเริ่ม 1–5 | 23 / 529 / 12,012 / 273,026 / 6,223,994 (ตรงกับ Fairy-Stockfish) |
| perft เทียบ `makruk_ref.py` | 360 ตำแหน่งสุ่ม (133 มีเบี้ยใกล้หงาย) ลึก 3–4: ต่าง 0 |
| สถานะการนับเทียบ `makruk_ref.py` | 300 เกม 67,794 ตำแหน่ง: ต่าง 0 |
| debug build (assert ทุกตา) bench | ผ่าน |
| NNUE engine เทียบ PyTorch (`makruk_cross_check.py` ใน trainer) | ต่างเฉลี่ย 0.46 สูงสุด 0.94 หน่วยภายใน |
| NNUE incremental เทียบคำนวณใหม่ (`nnuecheck`) | สุ่ม net 62,992 ครั้ง + net v1 21,535 ครั้ง + net v2 4,292 ครั้ง + net ปัจจุบัน 42,580 ครั้ง: ต่าง 0 |
| เกมแข่งเต็มเกม (`tests/makruk_match.py`) | มากกว่า 1,000 เกม (รวมกับ Fairy-Stockfish) ทุกตาถูกกติกา จบด้วยรุก/อับ/นับครบ/ซ้ำ/ขุนเปล่า ถูกต้อง |

## ข้อจำกัดที่ควรทราบ

- คะแนน `cp` = 100 ต่อเบี้ย 1 ตัว (ยังไม่มี WDL model ของหมากรุกไทย; `UCI_ShowWDL` ยังใช้ค่าของหมากรุกสากล)
- เมื่อตั้งตำแหน่งด้วย FEN ระหว่างการนับ ต้องใส่ counting ply ในช่อง halfmove (ถ้าใส่ 0 จะเริ่มนับใหม่จากตำแหน่งนั้น)
- PSQT ของ network เป็น 0 (trainer รุ่นนี้ไม่มี PSQT) ค่าประเมินทั้งหมดมาจาก layer stacks

## License

GPL v3 เหมือน Stockfish ต้นฉบับ (ดู `Copying.txt`)
