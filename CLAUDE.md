# DataMining_Project — GitHub Repo Popülerlik Analizi

CENG 3521 Data Mining dersi dönem projesi. Yönerge: `web_based_data_mining_project_handout_1.pdf` (klasörde varsa önce onu oku). Benimle Türkçe konuş, kısa ve sade açıkla. Kod, değişken adları ve yorumlar İngilizce olsun.

## Proje özeti
Public bir API'den **kendi topladığımız** veriyle uçtan uca veri madenciliği çalışması. Hazır veri seti (Kaggle vb.) yasak.
Değerlendirmede model skoru değil; gerekçe kalitesi, veri kaynağı belgeleme, leakage'dan kaçınma, doğru validasyon ve dürüst yorum puanlanıyor.

## Verilmiş kararlar (değiştirmeden önce bana sor)
- **Kaynak:** GitHub REST Search API (`/search/repositories`), token `GITHUB_TOKEN` ortam değişkeninde.
- **Araştırma sorusu:** Bir reponun özellikleri popülerlik bandını tahmin edebilir mi? Repolar anlamlı gruplara ayrılıyor mu?
- **Analiz birimi:** 1 satır = 1 repo.
- **Popülasyon:** 2019-01-01 – 2024-12-31 arası oluşturulmuş, fork olmayan, public, ≥10 yıldızlı repolar.
- **Örnekleme:** seed=42 ile rastgele 40 gün; her günün TÜM eşleşen repoları çekilir (gün içi "best match" yanlılığını önlemek için). 1000'den fazla sonucu olan günler zaman pencerelerine bölünür (Search API sorgu başına 1000 sonuç sınırı).
- **Hedef `star_band`:** low (10–49), medium (50–499), high (500+). Eşikler veriye bakmadan önce belirlendi — sonuçlara bakıp değiştirme.
- **Sayısal predictor'lar:** size_kb, open_issues, topics_count, description_len, repo_age_days, days_since_push (son ikisi created_at / pushed_at'ten türetilecek, referans tarih = `fetched_at`).
- **Kategorik predictor'lar:** language, license, owner_type, has_wiki, has_pages (+ has_discussions, archived).

## LEAKAGE KURALLARI (kritik)
- `stars`, `forks`, `watchers_count`, `subscribers_count` ASLA predictor olamaz. watchers_count = stargazers_count (hedefin kopyası); forks yıldızla birlikte biriken bir sonuç değişkeni. `forks` sadece EDA için tutulur.
- `repo_id`, `full_name`, `sample_day`, `raw_file`, `fetched_at` tanımlayıcı/metadata — predictor değil.
- Not: open_issues, size_kb, days_since_push yıldızlarla aynı anda (toplama anında) ölçülüyor; popülerliğin nedeni değil kısmen sonucu olabilir. Raporda tartışılmalı, nedensellik iddiası yok.
- Veriden öğrenen her ön işleme (imputer, scaler, encoder, feature selection, resampling, PCA) sklearn `Pipeline` içinde, sadece training fold'larda fit edilir.
- Train/test ayrımı modelden önce yapılır (stratified); test seti model seçimi bitene kadar kullanılmaz. Oversampling split'ten önce yapılmaz.

## Mevcut dosyalar
- `collect.py` — Phase 1 collector. Ham JSON'ları `data/raw/<gün>_<HHMMSS-HHMMSS>_p<sayfa>.json` olarak cache'ler, `data/raw/collection_log.csv`'ye log yazar. Rate limit / Retry-After'a uyar, rate-limit dışı 403'te durur, istekler arası 2.5 sn bekler. >1000 sonuçlu pencereleri ikiye böler.
- `build_dataset.py` — ham JSON'ları düzleştirip `data/interim/repos_flat.csv` üretir (sadece bölünmemiş pencereler), `star_band` ve `fetched_at` ekler. Temizlik kararı vermez.
- `requirements.txt`, `.gitignore`

## Klasör düzeni (bu yapıya uy)
```
data/raw/        # dokunulmaz ham veri (asla düzenleme/silme)
data/interim/    # düzleştirilmiş tablo
data/processed/  # temizlenmiş analiz verisi
notebooks/       # 02_cleaning, 03_eda, 04_clustering, 05_classification, 06_extension
reports/figures/ # rapora girecek grafikler
```

## Yapılacaklar (yönergedeki aşamalar)
1. **Toplama** ✅ script hazır → ≥1000 temiz kayıt, veri sözlüğü, etik notu (kaynak, lisans/ToS, API kullanıldı, hız sınırı, kişisel veri yok).
2. **Temizleme:** duplicate (repo_id), eksik değer (license/language → "Unknown"), tip dönüşümü, feature engineering, temizlik log'u ve önce/sonra satır sayıları.
3. **EDA + istatistik:** her önemli sayısal değişken için mean, median, mode, varyans, std (sample, n−1), min, max, çeyrekler, IQR, skewness, kurtosis (excess olduğunu belirt), CV. Histogram, boxplot, Q-Q, normallik testi (+ büyük örneklem sınırlaması), 1.5×IQR aykırı değer, Spearman/Pearson korelasyon heatmap + scatter, 1 hipotez testi (H0/H1, varsayımlar, effect size, ör. Kruskal–Wallis band'lara göre), 1 adet %95 güven aralığı. İstatistikleri yorumla, sadece yazdırma.
4. **Kümeleme:** hedef hariç; standardize; K-means k=2..10 elbow + silhouette; ikinci yöntem (hiyerarşik + dendrogram veya DBSCAN); PCA 2B (eksenlerde açıklanan varyans); orijinal ölçekte küme profilleri.
5. **Sınıflandırma:** DummyClassifier baseline + ≥3 model (ör. LogisticRegression, RandomForest, GradientBoosting); stratified 5-fold CV; her model için GridSearchCV; macro-F1, per-class metrikler, confusion matrix; sınıf dengesizliğini tartış; permutation importance; nedensellik iddiası yok.
6. **Extension (tek bir tane):** henüz seçilmedi — önerim regresyon (log(stars) tahmini) veya description üzerinden text mining.

## Çalışma kuralları
- `random_state=42` her yerde. Paket sürümlerini ve veri erişim tarihini kaydet.
- Token'ı asla koda, notebook'a veya git'e yazma; `.env` ve `data/raw/` `.gitignore`'da olsun.
- `data/raw/` içindeki dosyaları hiçbir zaman değiştirme.
- Her grafiğe başlık, eksen etiketi ve rapor için açıklama yaz; `reports/figures/`'a kaydet.
- Bir karar verdiğinde (eşik, imputasyon, aykırı değer işlemi) gerekçesini notebook'ta markdown hücresiyle yaz — raporda lazım olacak.
