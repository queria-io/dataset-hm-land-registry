# イングランドとウェールズの住宅売買価格

HM Land Registry の Price Paid Data を1995年から譲渡証書の暦年で集計します。スコットランド・北アイルランドは含みません。住宅の種類は D（一戸建て）、S（二戸一）、T（長屋）、F（集合住宅）。その他を除きます。新築 Y、中古 N。各軸で ALL と内訳の重複に注意してください。

自治体の中古長屋の通常売買を調べます。

```sql
select year, sales, lower_quartile_gbp, median_price_gbp, upper_quartile_gbp, is_provisional
from hm_land_registry.housing.prices_by_area_annual
where area_level='local_authority' and area_code='E09000001'
  and category='A' and property_type='T' and new_build='N'
order by year;
```

小地域で年別に住宅の種類と新築・中古を比べます。

```sql
select year, property_type, new_build, sales, is_suppressed, median_price_gbp
from hm_land_registry.housing.prices_by_area_annual
where area_level='lsoa' and area_code='E01000001' and category='A'
  and property_type <> 'ALL' and new_build <> 'ALL'
order by year, property_type, new_build;
```

- 1年で10件未満は件数のみ、0件は行なし。価格は名目英ポンドの連続分位点です。直近2か月を含む年は登録途上で、以前にも遅れや訂正があります。
- A は通常の売買、B は差し押さえや賃貸用・法人への譲渡などで2013年10月から識別。識別開始前の譲渡日を持つ B もあるため、当時の売買を網羅するとは限りません。長期比較は A に限定しても区分変更に注意してください。無償譲渡、割引のある公営住宅の払い下げ、7年以下の賃借権などは含みません。
- 郵便番号を2026年11月の ONSPD（廃止分を含む）で対応づけます。対応しない売買は全域のみに含みます。郵便番号の再利用や境界変更で誤差があります。小地域と自治体は独立に集計します。
- 日本の住宅売買と同じく成約額の分布を表し、同じ期間と住宅種類に絞れば増減の方向を比べられます。収録範囲・通貨・物件構成は異なります。日本の地価は土地の単価、米国の持ち家価格は所有者の回答です。面積がなく平米単価は求められません。構成を調整する住宅価格指数とは伸び率が異なります。

## 再作成

初回は git clone https://github.com/queria-io/dataset-shared.git shared を実行します。配布元の[配布ページ](https://www.gov.uk/government/statistical-data-sets/price-paid-data-downloads)で対象月を確認します。対象月は自動判定し、RELEASE_MONTH を指定した場合は配布中の版との一致を確認します。

```sh
DBT_PROFILES_DIR=ci uv run python main.py
```

毎月、訂正・取消済みの[全期間 CSV](https://www.gov.uk/government/statistical-data-sets/price-paid-data-single-file)を取り直します。過年の変更も反映し、差分の適用順序に依存しません。取得を許可された原本が手元にあるときは data/sales/pp-complete.csv と data/ons.zip を置き OFFLINE=1 と RELEASE_MONTH（例 2026-10）を付けます。1年だけの試験は別の作業場所で data/sales/pp-2025.csv と data/ons.zip を置き OFFLINE=1 FIRST_YEAR=2025 LAST_YEAR=2025 RELEASE_MONTH=2026-10 を指定します。data と target は公開しません。

配布先の robots.txt が 403 のときは、公式の全期間版ページに掲載された CSV だけを直接取得します。CSV 自体の 403・429 や robots.txt の明示的な禁止はそのまま停止します。

- uv run python compare.py で2026年10月版 UK HPI の非季調月次指数を12か月平均し、通常売買中央値との前年比の差（ポイント）を target/comparison.csv に書きます。価格指数のデータを配布しません。uv run python diagnose.py は絶対差10ポイント超について小地域・種類・新旧ごとの重みをそろえ、両年で件数が少ない方に合わせた加重中央値と幾何平均で感度を確認します。
- uv run python reconcile.py 'previous/*.csv' changes.csv 'revised/*.csv' で前月全件に1か月の差分を適用した入力と当月全件を比較します。ID の重複、前提に合わない変更、差異があれば失敗します。

uv run python validate.py で主キー、列説明、README の SQL を検査できます。新しい出力ファイル名を引数に指定すると、集計表だけの DuckDB ファイルを作ります。

## 出典と利用条件

[HM Land Registry](https://www.gov.uk/government/statistical-data-sets/price-paid-data-downloads) の住所部分は第三者の条件が別途適用されます。住宅価格情報のために地域別に集計し、原票・住所は収録しません。[ONS Postcode Directory](https://www.arcgis.com/home/item.html?id=c30935856807445cb57da840abf54b29) は[北アイルランドを除外](https://www.ons.gov.uk/methodology/geography/licences)。集計値の利用時には [OGL v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/) に従い以下を表示してください。

Contains HM Land Registry data © Crown copyright and database right 2021. This data is licensed under the Open Government Licence v3.0.
Contains OS data © Crown copyright and database right 2026
Contains Royal Mail data © Royal Mail copyright and database right 2026
Source: Office for National Statistics licensed under the Open Government Licence v.3.0

前月の全量版を保存していない場合は、同じ更新日の[月次差分](https://www.gov.uk/government/statistical-data-sets/price-paid-data-downloads)と年別 CSV を別途用意します。次の例では2025年版を照合し、月次全体について追加・変更後の値と削除後の不在を確認します。前月からの再現性は別途 reconcile.py で確認します。

```sh
uv run python audit.py data/sales/pp-complete.csv data/pp-monthly-update-new-version.csv data/pp-2025.csv 2025
```
