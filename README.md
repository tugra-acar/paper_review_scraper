# paper-review-automation

Akademik paper'ları toplu şekilde bulup bir AI paper-review agent'ından
([paperreview.ai](https://paperreview.ai), Stanford Agentic Reviewer)
geçiren ve sonucu kalıcı olarak arşivleyen bir toplu veri toplama pipeline'ı
— bir review agent'ı gerçek, çeşitli paper'larla besleyip çıktısını
(review metni + orijinal paper meta verisi) bir Google Doc + Sheet arşivinde
biriktirmek için.

Şu anki config, adayları iki kaynaktan seçiyor: Boğaziçi CmpE hocalarının
paper'ları (yazar bazlı) ve 6 domain'in (Communication Networking, AI,
Mathematics, Physics, Material Science, Chemistry) highly-cited + ara sıra
düşük atıflı paper'ları (konu bazlı, OpenAlex üzerinden). Bu seçim mantığı
`config.py`/`pipeline/paper_selection.py`'de — istenirse tamamen farklı bir
paper havuzuna kolayca uyarlanabilir.

## Proje yapısı

```
config.py, local_settings.py     kök seviyede — her yerden import edilir
run_submit.py, run_harvest.py,   çalıştırılan entrypoint'ler (kök seviyede)
orchestrator.py, first_login.py,
institutional_login.py,
google_auth.py, test_docs_sheet.py
pipeline/                        çekirdek kütüphane kodu
    browser.py, state.py, shortname.py, paper_selection.py,
    submit_review.py, harvest_review.py,
    google_docs_api.py, google_sheet_api.py
    sources/                     paper keşfi + PDF indirme entegrasyonları
        openalex.py, bogazici_faculty.py, pdf_fetch.py
```

## Nasıl çalışıyor

```
paper_selection.py  →  OpenAlex'ten aday paper listesi çıkarır
        │              (Boğaziçi hocaları + 6 domain, round-robin çeşitlilik,
        │               PDF'i gerçekten indirilebilir olanlar önceden filtrelenir)
        ▼
run_submit.py        →  her paper'ı paperreview.ai'ye submit eder (Selenium),
        │                 dönen review token'ından review URL'i state.json'a
        │                 "pending_review" olarak kaydeder
        ▼
run_harvest.py       →  pending review'leri periyodik kontrol eder; hazır
        │                 olan bir review görünce metnini çeker, bir Google
        │                 Doc'a (Docs API) yazar, Sheet'e (Sheets API) satır
        │                 ekler, state'i "done" yapar
        ▼
orchestrator.py      →  submit + harvest'i tek bir gece koşusunda interleave eder
```

paperreview.ai'nin resmi bir API'si yok, o yüzden o taraf gerçek bir Chrome
oturumu üzerinden Selenium ile yürüyor. Docs/Drive/Sheets tarafı ise gerçek
Google API'siyle çalışıyor (Selenium ile de denendi, ama Google'ın Türkçe
locale'deki özel dropdown menüleri programatik tıklamalara güvenilir yanıt
vermedi).

## Kurulum

```bash
cd paper-review-automation
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

### 1. Kişisel ayarlar

```bash
cp local_settings.example.py local_settings.py
```
`local_settings.py`'yi kendi bilgilerinle doldur: submit email'in, hedef
Google Sheet linki (örnek `Paper Reviews.xlsx`'i Google Sheets'e aktarıp aynı
kolon yapısıyla — `ShortName, Year, Title, First Author, Domain Labels,
Keywords, ReviewSystem LINK, RAW ReviewContent ON GDRIVE, Reviewer` — ve aynı
sheet adlarıyla — `ComputerEng, Mathematics, Physics, Material Science,
Chemistry` — oluştur), Drive klasör linki, Sheet'e yazılacak Reviewer adı.
Bu dosya `.gitignore`'da, asla commit'lenmez.

### 2. paperreview.ai submit'i için Google girişi (Selenium profili)

```bash
python3 first_login.py
```
Açılan Chrome'da Google hesabına giriş yap, terminale dönüp Enter'a bas. Bu
profil `chrome-profile/` altında kalıcı olarak saklanır (gitignored);
sonraki (headless dahil) çalıştırmalar aynı oturumu kullanır.

### 3. Docs/Drive/Sheets için Google Cloud OAuth kurulumu (tek seferlik)

1. https://console.cloud.google.com/ → yeni proje oluştur.
2. Sol menü → APIs & Services → Library. Şunları tek tek arayıp "Enable" de:
   **Google Docs API**, **Google Drive API**, **Google Sheets API**.
3. Sol menü → **Google Auth Platform** → "Get started":
   - **App information**: App name, User support email (kendi email'in) → Next
   - **Audience**: **External** → Next
   - **Contact information**: kendi email'in → Next
   - **Finish**: "I agree to the Google API Services: User Data Policy" → Continue
4. **Audience** sekmesi → "Test users" altına kendi email'ini ekle.
5. **Clients** sekmesi → **+ Create client** → Application type: **Desktop app**
   → oluştur → JSON'ı indir → proje köküne `credentials.json` olarak kaydet
   (gitignored).
6. Yetkilendirmeyi tamamla (bir kere; tarayıcı açılıp izin isteyecek —
   "unverified app" uyarısı çıkarsa "Advanced" → "Go to (app name)" ile devam et):
   ```bash
   python3 google_auth.py
   ```
   Bu `token.json`'ı kaydeder (gitignored); sonraki tüm çalıştırmalar bunu
   otomatik yeniler.

### 4. Kurumsal erişim (paywall'lı PDF'ler için, opsiyonel ama önerilir)

OpenAlex bazı paper'ları "açık erişim" diye işaretliyor ama gerçek yayıncı
(ACM, APS, Elsevier...) programatik istekleri 401/403 ile engelliyor.
`pipeline/sources/pdf_fetch.py` önce düz `requests` dener, 401/403 alırsa aynı kalıcı
Chrome profili üzerinden gerçek bir sekmeyle tekrar dener — eğer o profilde
ilgili yayıncıya kurumsal (Shibboleth/SAML) giriş yapılmışsa bu genelde hem
bot-engelini hem paywall'ı aşar.

```bash
python3 institutional_login.py
```
Sırayla ACM/IEEE/APS/ScienceDirect/SpringerLink/Wiley açılır; "Institutional
Login" → kendi üniversiten → SSO ile giriş yaparsın (şifreni hiçbir script
görmez/saklamaz). Şu an test edilenler: ACM, APS, Elsevier/JBC üzerinde
çalışıyor; IEEE'nin eski `stamp.jsp` indirme akışı Chrome'un native "riskli
dosya" arayüzüne takılıyor, henüz çözülmedi (bkz. Bilinen Kısıtlar).

Bu adım olmadan da araç çalışır — sadece paywall'lı klasik paper'lar `no_pdf`
olarak atlanır.

## Kullanım

```bash
python3 run_submit.py --dry-run --target 15    # sadece paper seçimini gösterir, submit etmez
python3 run_submit.py --target 1                # tek paper, headed — akışı izle
python3 run_harvest.py --once                    # hazır review varsa Doc+Sheet'e işler
```

Normal (gece) kullanım — **Mac'in uykuya geçmesini `caffeinate` ile engelle**,
yoksa uzun bekleme sırasında Chrome oturumu kopar:
```bash
caffeinate -i python3 orchestrator.py --target 100 --hours 7 --headless
```

### Nightly otomatik çalıştırma (launchd)

```bash
cp launchd/com.tugra.paperreview.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.tugra.paperreview.plist
```
Her gece saat 01:00'de (plist zaten `caffeinate` ile sarmalı) çalışır. Loglar
`logs/` altında (`launchd.out.log`, `orchestrator.log`, `submit.log`,
`harvest.log`). Durdurmak için:
```bash
launchctl unload ~/Library/LaunchAgents/com.tugra.paperreview.plist
```

## Durum takibi

`state/state.json` her paper'ın OpenAlex ID'sine göre durumunu tutar:
`pending_review` → `review_ready` → `done`, ya da `no_pdf` / `submit_failed`
/ `harvest_failed`. Aynı paper bir daha aday listesine girmez (dedup bu
dosyaya göre) — `submit_failed`/`harvest_failed` teknik hatalar retry-edilir,
`no_pdf`/`done`/`pending_review` kalıcı olarak dışlanır.

## Bilinen kısıtlar

- **paperreview.ai rate limit'i agresif ve kümülatif.** Test edildi
  (2026-07): 2-5 submit sonra "Rate Limit Exceeded" tetikleniyor, 20dk
  bekleme her zaman yetmiyor (kümülatif, muhtemelen saatlik/günlük bir kota,
  IP bazlı). `RATE_LIMIT_BACKOFF_SECONDS` bu durumda bekleyip devam eder ama
  gecede 100 paper hedefi bu ücretsiz servisin gerçek kapasitesiyle her zaman
  tutmayabilir. Daha yüksek limit gerekiyorsa en temiz yol Stanford ML
  Group'a (`aireviewer@cs.stanford.edu`) yazıp whitelist istemek.
- **IEEE Xplore PDF indirme çalışmıyor.** Kurumsal giriş başarılı oluyor
  ("Access provided by..." görünüyor) ama IEEE'nin eski `stamp.jsp`/
  `getPDF.jsp` akışı Chrome'un native (DOM dışı, Selenium'un erişemediği)
  "bu dosya riskli olabilir" arayüzüne takılıyor. ACM/APS/Elsevier gibi
  diğer büyük yayıncılarda sorun yok.
- **Chrome oturumu ölürse** (Mac uykuya geçti, çökme vb.) script'ler bunu
  tespit edip düzgünce durur, ama arkada öksüz kalan Chrome süreci
  `chrome-profile/`'daki kilidi tutmaya devam edebilir — bir sonraki
  çalıştırma "invalid session" hatası verirse `ps aux | grep chrome-profile`
  ile öksüz süreci bulup kapat.
