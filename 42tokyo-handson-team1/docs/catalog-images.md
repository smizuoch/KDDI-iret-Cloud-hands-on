# 商品一覧のイメージ写真

商品写真は組み込みの ImageGen で生成したイメージです。実商品の外観・内容量・原材料の確認には使えません。商品情報はデータベースから表示します。

4列4行の素材のうち、先頭15枚を初期商品データの順に対応させ、各302 × 302ピクセルの WebP として `app/static/products/<商品ID>.webp` に保存しました。アイコンは Lucide 0.468.0 です。ライセンスは `app/static/lucide.LICENSE` にあります。

## 生成プロンプト

```text
One high-resolution SQUARE photographic sprite sheet for a Japanese souvenir store, arranged in an EXACT 4 by 4 grid, four equally sized perfect square cells across and four rows down. Full bleed with NO gutters or dividers at all, no frames. Each of the sixteen squares is a separate, art-directed, photorealistic boutique food photograph. A different plate, warm natural light, soft shadows, appetizing macro detail, authentic Japanese wagashi, clear shapes and elegant natural backgrounds. Keep each food centered in its own cell and away from its borders. Absolutely no words, lettering, graphics, labels, packaging text or people.
Row 1 from left: (1) Beautiful closeup cut halves of Japanese dorayaki pancakes with THICK matcha green filling and dark azuki, on a pale ceramic plate with a green maple leaf on sage green cloth. (2) Soft domed round golden brown castella manju buns, one sliced revealing yellow cake and dark red bean center, on a deep navy Japanese plate, warm honey wood background. (3) Beautiful Japanese traditional patterned round pressed wafer monaka, beige with embossed flower crest, one split to reveal smooth dense dark red beans, on a pink stoneware plate on light pink cloth. (4) Dark brown crunchy cylindrical sticks of Japanese black sugar fugashi.
Row 2: (1) three skewers of glossy golden mitarashi dango. (2) Golden butter cookies. (3) petite rich cream cheesecake in a clear glass cup. (4) Pretty pastel pink yellow and green macarons on ivory.
Row 3: (1) rectangular golden financiers on a plate. (2) sliced golden crunchy plain bread rusks stacked. (3) red spicy round senbei crackers. (4) open unlabelled tin of glazed bite-sized yakitori chicken.
Row 4: (1) Japanese round senbei crackers with nori strips. (2) Whole peanuts in caramel brown miso sauce in a small bowl. (3) Japanese dried scallops (golden dried round scallop muscles). (4) Tatami and a small green teacup.
Precise technical sprite sheet. Follow grid exactly. First horizontal row must show exactly four square photos. Each photo should look like a Japanese artisan confectionery catalog, natural and richly saturated.
```
