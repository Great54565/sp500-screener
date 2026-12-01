# คัดหุ้น S&P 500 (Quant Screener)

เว็บส่วนตัวที่จัดอันดับหุ้นทุกตัวใน S&P 500 ด้วยคะแนน 3 ด้าน คือ ถูก (Value), คุณภาพ (Quality) และปันผล (Dividend) ปรับน้ำหนักคะแนนได้ และกดดูรายละเอียดหุ้นรายตัวได้ ข้อมูลอัปเดตเองทุกวันตอน 05:30 น. เวลาไทย (อังคารถึงเสาร์)

- เอกสารออกแบบ: `docs/superpowers/specs/2026-12-01-sp500-screener-design.md`
- ข้อมูลมาจาก Yahoo Finance ผ่าน `yfinance` และใช้ส่วนตัวเท่านั้น ห้ามเปิดเว็บให้คนทั่วไปเข้าดู

## โครงสร้าง

| ส่วน | อยู่ที่ไหน |
|---|---|
| โค้ด (repo นี้, Public) | สคริปต์ Python ใน `screener/`, หน้าเว็บใน `site/`, ตัวดึงราคาใน `functions/api/quote.js` |
| ข้อมูลและ cache (repo แยก, Private) | GitHub Actions clone มาที่ `data-repo/` แล้ว push กลับทุกวัน |
| หน้าเว็บ | Cloudflare Pages ล็อกด้วย Cloudflare Access ให้เข้าได้เฉพาะอีเมลคุณ |

**ห้าม commit ข้อมูลหุ้น, API key หรือ token ลง repo นี้** เพราะ repo เป็น Public ทุกคนอ่านได้

## ตั้งค่าครั้งแรก (ทำตามลำดับ)

### 1. สร้าง repo 2 ตัวบน GitHub (บัญชีเดิม)
1. repo **Public** ชื่อเช่น `sp500-screener` แล้ว push โค้ดนี้ขึ้นไป
2. repo **Private** ชื่อเช่น `sp500-data` ให้ติ๊ก "Add a README file" ตอนสร้าง (จะได้มี branch `main`)

### 2. ทดสอบแหล่งข้อมูลก่อน
1. ใน repo Public ไปที่แท็บ **Actions** แล้วเลือก workflow **probe** จากนั้นกด **Run workflow**
2. เปิดผลการรัน ดูตารางใน Summary
3. ถ้า `targets`, `earnings_dates` หรือ `dividends` ได้ต่ำกว่า 80% หรือมีข้อความ `Too Many Requests` ให้หยุดตรงนี้แล้วส่งผลมาให้ Claude ดูก่อน

### 3. สร้างโปรเจกต์ Cloudflare Pages
1. ใน Cloudflare Dashboard ไปที่ **Workers & Pages** แล้วกด **Create** จากนั้นเลือกแท็บ **Pages** และกด **Upload assets**
2. ตั้งชื่อโปรเจกต์ เช่น `sp500-screener` แล้วอัปโหลดไฟล์อะไรก็ได้ 1 ไฟล์เพื่อสร้างโปรเจกต์ (ระบบจะเขียนทับเองทีหลัง)
3. จดชื่อโปรเจกต์ และ **Account ID** (อยู่ในหน้า Workers & Pages ด้านขวา)

### 4. สร้าง Cloudflare API token
1. ไปที่ **My Profile** › **API Tokens** แล้วกด **Create Token** จากนั้นเลือก **Create Custom Token**
2. ใส่ Permissions: **Account** › **Cloudflare Pages** › **Edit** เท่านั้น
3. คัดลอก token เก็บไว้ (เห็นครั้งเดียว)

### 5. สร้าง GitHub token สำหรับ repo ข้อมูล
1. GitHub › **Settings** › **Developer settings** › **Personal access tokens** › **Fine-grained tokens** › **Generate new token**
2. Repository access: **Only select repositories** แล้วเลือกเฉพาะ `sp500-data`
3. Permissions: **Contents** = **Read and write**
4. ตั้งวันหมดอายุตามสะดวก (เมื่อหมดอายุ ระบบรายวันจะล้มเหลวจนกว่าจะสร้างใหม่)

### 6. ใส่ Secrets ใน repo Public
ไปที่ **Settings** › **Secrets and variables** › **Actions** › **New repository secret** แล้วเพิ่ม 5 ตัวนี้:

| ชื่อ | ค่า |
|---|---|
| `CLOUDFLARE_API_TOKEN` | token จากข้อ 4 |
| `CLOUDFLARE_ACCOUNT_ID` | Account ID จากข้อ 3 |
| `CF_PAGES_PROJECT` | ชื่อโปรเจกต์ Pages จากข้อ 3 |
| `DATA_REPO_TOKEN` | token จากข้อ 5 |
| `DATA_REPO` | `ชื่อบัญชีของคุณ/sp500-data` |

### 7. ล็อกหน้าเว็บด้วย Cloudflare Access
1. Cloudflare Dashboard › **Zero Trust** › **Access** › **Applications** › **Add an application** › **Self-hosted**
2. Domain: `<ชื่อโปรเจกต์>.pages.dev` และเพิ่มอีกรายการ `*.<ชื่อโปรเจกต์>.pages.dev` (ล็อก preview ด้วย)
3. Policy: Action **Allow**, Include **Emails** = อีเมลของคุณ
4. วิธีล็อกอิน: **One-time PIN** (รหัสส่งทางอีเมล)
5. เปิดเว็บในหน้าต่างไม่ระบุตัวตน ต้องเจอหน้าขอรหัสก่อนเข้า ถ้าเข้าได้เลย แปลว่ายังไม่ได้ล็อก

เมนูของ Cloudflare อาจเปลี่ยนชื่อได้ ถ้าหาไม่เจอให้ค้นในเอกสาร Cloudflare หัวข้อ "Access self-hosted application"

### 8. รันครั้งแรก
1. แท็บ **Actions** › workflow **daily** › **Run workflow**
2. รอบแรกจะได้ข้อมูลพื้นฐานประมาณ 100 ตัว ที่เหลือแสดงเป็น "รอข้อมูล" ระบบจะเก็บครบเองภายในราว 5 วันทำการ (หรือกดรันเองวันละครั้ง)
3. เปิดหน้ารายละเอียดหุ้นสักตัว ราคาหัวการ์ดควรเปลี่ยนเป็น "ราคาล่าสุด (ดีเลย์)" ถ้ายังเป็น "ราคาปิด" แปลว่าตัวดึงราคาสดใช้ไม่ได้ (หน้าเว็บยังใช้งานได้ตามปกติ)

## ใช้งานประจำ

- **รายชื่อหุ้นที่มี DR ในไทย:** แก้ไฟล์ `config/dr_list.csv` บรรทัดละหนึ่งหุ้น เช่น `GOOGL,GOOGL80;GOOGL01` (ใช้ ticker แบบ Yahoo เช่น `BRK-B` และคั่นหลาย DR ด้วย `;`)
- **ถ้าระบบรายวันหยุดเอง:** GitHub ปิดตารางเวลาของ repo Public ที่ไม่มี commit นาน 60 วัน workflow มีขั้นตอนเปิดซ้ำให้อัตโนมัติแล้ว ถ้ายังถูกปิด ให้ไปที่แท็บ Actions › daily แล้วกด **Enable workflow**
- **จำนวนหุ้นที่อัปเดตต่อวัน / ความถี่:** แก้ `config/settings.yaml`
- **ถ้ามีป้ายสีส้ม "ข้อมูลเก่ากว่า 3 วันทำการ":** ไปดูแท็บ Actions ว่า workflow `daily` ล้มเหลวเพราะอะไร สาเหตุที่พบบ่อยคือ Yahoo บล็อกชั่วคราว (รอแล้วรันใหม่) หรือ token หมดอายุ

## พัฒนาบนเครื่อง

```bash
pip install -r requirements.txt
python -m pytest -q
node --test site/assets/score.test.mjs
cd site && python -m http.server 8000   # แล้วเปิด http://localhost:8000/index.html?data=dev-sample
```

ไฟล์ใน `site/dev-sample/` เป็นข้อมูลปลอมสำหรับดูหน้าตาเท่านั้น
