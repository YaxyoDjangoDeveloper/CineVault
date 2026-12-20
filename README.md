# CineVault

CineVault — shaxsiy kino kolleksiyasini boshqarish uchun Flask va SQLite asosida yaratilgan lokal web-ilova.

## Asosiy imkoniyatlar

- **Dashboard**: jami kinolar, ko'rilganlar, ko'rilmaganlar va o'rtacha reyting statistikasi.
- **Kino qo'shish**: nomi, tavsifi, janri, chiqqan yili, reytingi (0–10), poster rasmi va YouTube trailer havolasi bilan kino qo'shish.
- **Poster yuklash**: JPG, JPEG, PNG, WEBP formatlari (maksimal 5 MB), xavfsiz fayl nomi (`secure_filename`) va default poster qo'llab-quvvatlashi.
- **Kino katalogi**: Bootstrap 5 dark cinema cardlar, nom bo'yicha qidiruv, janr va status bo'yicha filterlash, reyting bo'yicha saralash (`GET` so'rovlari orqali).
- **Kino detail sahifasi**: katta poster, to'liq ma'lumot va xavfsiz YouTube embed iframe.
- **Tahrirlash va o'chirish**: poster rasmini almashtirishda eski faylni avtomatik tozalash, o'chirishdan oldin tasdiqlash oynasi.

## Loyihani lokal kompyuterda ishga tushirish

### 1. Virtual muhit (venv) yaratish va faollashtirish

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 2. Kerakli paketlarni o'rnatish

```bash
pip install -r requirements.txt
```

### 3. Ilovani ishga tushirish

```bash
python app.py
```

Ilova ishga tushganda `instance/cinevault.db` SQLite ma'lumotlar bazasi avtomatik yaratiladi.

Brauzerda quyidagi manzilni oching:
```
http://127.0.0.1:5000
```
