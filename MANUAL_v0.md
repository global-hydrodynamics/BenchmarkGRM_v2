# 暫定利用マニュアル — 開発中（2026年10月）

Benchmark_v2 は開発中です。本書は現在の実装を利用するための暫定マニュアルであり、確定した技術仕様ではありません。日本語版を章ごとに確認し、実際の実行結果を反映して更新します。

**今回の確認範囲：** 第1章はソースコード、シェルスクリプト、設定と文書の照合に基づきます。本章の作成時には処理を実行していません。第2章・第3章の実行手順と結果は、今後の動作確認で確定します。

## 目次

- [第1章　概要](#section-1)
- [第2章　クイックスタート：1年分のサンプル](#section-2)
- [第3章　長期間テスト：約30年の評価](#section-3)
- [第4章　設定とトラブルシューティング](#section-4)

<a id="section-1"></a>

## 第1章　概要

### 1.1 目的と現在の対象

Benchmark_v2 は、全球河川モデルの計算結果を観測と比較し、モデル実験間の性能や改善を評価するためのフレームワークです。Zhou et al. (2025), *Benchmark framework for global river models*, JAMES（[論文](https://doi.org/10.1029/2024MS004379)）を基礎として、観測・モデルデータの準備、地点ごとの比較、指標の計算、集計と可視化を段階的に行います。

現在の評価対象は、**GRDC の日流量 Q と CaMa-Flood の計算流量**です。日付と観測地点を対応させた比較、14種類の地点別指標、Improvement Index（IMI）、ハイドログラフ、地点選択と分析図・集計表が実装されています。水位 WSE、水面積 WSA、他の観測製品への統合評価は今後の拡張対象です。

実装されていることと、任意のデータで動作確認済みであることは区別してください。長期間・本番データを含む処理全体の実行確認は、使用する入力と設定に対して必要です。1年分のサンプルは機能と処理のつながりを確認する用途であり、安定したモデル順位を決めるための根拠にはしません。

### 1.2 処理の流れと5つのモジュール

観測データとモデル出力をそれぞれ準備した後、観測地点に対応するモデル流量を取り出し、日付を合わせて評価します。計算した指標や IMI を使って、評価対象地点の選択、比較図の作成、集計を行います。

```mermaid
flowchart TD
    O["Observation：観測データの準備"] -->|地点情報| U["Matchup：モデル流量の地点抽出"]
    M["Models：モデル出力の準備"] -->|格子データ| U
    O -->|観測流量| T["Metrics：日付対応・指標・IMI"]
    U -->|地点別モデル流量| T
    T -->|保存済みの指標・IMI| A["Analysis：地点選択・比較・集計"]
```

| モジュール | 役割 | 主な出力 |
| --- | --- | --- |
| Observation（`observation/`） | 地点一覧を作成し、GRDC の元データを共通形式へ変換する。観測期間・流量の診断図も作成する。 | `discharge.nc`、`stations.csv`、`metadata.yaml`、地点一覧、観測診断図 |
| Models（`models/`） | CaMa-Flood 出力を利用するための CTL を用意し、必要に応じて GrADS バイナリを年別 NetCDF に変換する。モデル計算自体は利用者が別途行う。 | CTL、年別の格子 NetCDF |
| Matchup（`matchup/`） | 既存の観測地点・格子割当を使い、モデル格子から地点別の計算流量を抽出する。 | `<OBS_PRODUCT>_discharge.nc`、地点別テキスト、地点サマリー CSV |
| Metrics（`metrics/`） | 観測と計算を地点 ID・日付で対応させ、地点別指標と基準実験に対する IMI を計算する。ハイドログラフや全球指標図も作成する。 | 指標・IMI の CSV／NetCDF、PDF |
| Analysis（`analysis/`） | 保存済み結果を使い、観測の利用可能性による地点選択、実験間比較、集計と可視化を行う。 | 地点選択表、スコア表、CDF、散布図、流域面積別の分析図、集計 CSV／JSON |

Matchup は、`map/` にある地図情報と既存の格子割当表を利用します。新しい割当表を作る処理は、この抽出手順に含まれません。**格子 NetCDF への変換は任意**で、Matchup は対応する CTL がある GrADS バイナリからの直接抽出にも対応しています。

Observation の変換では、地点の欠測率やモデル性能によって観測を除外しません。Metrics は欠測や未定義の指標を記録したまま地点を保持し、Analysis で用途に応じた評価対象を定めます。Analysis の既定の観測選択は欠測率20%以下です。非加重分析と流域面積クラス間の寄与をそろえる加重分析があり、各集計の対象地点や件数を確認して解釈します。

### 1.3 基本的なディレクトリ構成

```text
Benchmark_v2/
├── MANUAL.md       # 本マニュアル
├── observation/    # 地点一覧・観測時系列の準備
├── models/         # モデル格子データと形式変換
├── matchup/        # 観測地点に対応するモデル時系列
├── metrics/        # 地点別の指標・IMI・診断図
├── analysis/       # 地点選択・比較・集計
├── map/            # 地図、格子割当、サブ流域情報
├── settings/       # 本番用の共通設定と製品別設定
├── docs/           # 開発状況・参考資料
├── legacy/         # 旧版と上流コードの参照用資料
└── tests/          # 自動検証用のコード
```

各モジュールの `scripts/` に処理コード、直下のシェルスクリプトに実行設定があります。モデルの格子データは `models/`、抽出した地点別データは `matchup/` に保存します。観測製品は `OBS_PRODUCT`、モデルデータのまとまりは `DATASET`、個々の計算実験は実験名で指定します。

観測サンプルは `observation/sample_discharge/`、本番用 GRDC は `observation/discharge/GRDC_2019/` に配置します。本マニュアルでは、**実観測の代わりに合成流量を使う、100地点の動作確認用サンプル `GRDC_dummy`** を使用します。ライセンスに配慮し、既存の実GRDC流量ファイルは今後、合成データへ置き換えます。合成流量から得た指標は動作確認用であり、実観測に基づくモデル性能を示しません。

サンプルでも、元ファイルがない地点は欠測として保持します。変換処理は欠測流量を補間・生成しません。合成データへの置換は、この変換処理とは別に行う準備作業です。

GitHub のコードだけですべての入力がそろうとは限りません。モデルの格子バイナリ・NetCDF、本番観測などはローカルに用意します。

### 1.4 サンプル処理と長期間・本番処理

| 項目 | サンプル処理 | 長期間・本番処理 |
| --- | --- | --- |
| スクリプト接頭辞 | `s*.sh` | `t*.sh` |
| 観測製品 | `GRDC_dummy` | `GRDC_2019` |
| 主なモデルデータ名 | `sample_cmf_v430`（NetCDF）、`sample_cmf_v430_bin`（GrADS） | `test_cmf_v430_bin`（GrADS） |
| 現在の既定評価期間 | 1990年の1年間 | 1990–2020年の両端を含む31年間 |
| 主な設定方法 | 各スクリプトの `USER SETTINGS` を直接編集 | `settings/common.sh`、`settings/GRDC_2019.sh` とスクリプトごとの設定 |

基準実験は `glb_15min_kine`、比較実験は `glb_15min_full` と `glb_15min_nofld` が既定です。基準実験と比較実験の役割は、指標の改善や相対比較の解釈に関わるため、一連の処理でそろえます。

スクリプトの番号は各モジュール内の手順を表します。同じ番号でも処理は異なり、番号だけで全体の実行順序を決めることはできません。例えば、観測の変換は `observation/s12-GRDC_dummy_convert.sh`、日流量の指標計算は `metrics/s11-GRDC_dummy_daily.sh` です。具体的なコマンドと順序は第2章・第3章で確認します。

モデルの元レコードの日付ラベルと、Metrics・Analysis の評価日付は区別します。前者と後者の関係は入力の時間規約で決まり、同じ文字列の期間を指定するだけでは日付の対応を保証しません。詳細な設定と日付の意味は [設定ガイド](settings/README.md) を参照してください。

### 1.5 詳細仕様と確認状況の参照先

本書は処理の目的と利用手順を説明します。入出力形式や制約の詳細は、[Observation](observation/README.md)、[Models](models/README.md)、[Matchup](matchup/README.md)、[Metrics](metrics/README.md)、[Analysis](analysis/README.md) の各ガイドを参照してください。過去の検証結果と未解決事項は [開発状況](docs/development_status.md) に記録されています。本書の各章を作成する際には、関連する README も実装と照合して更新します。本書は簡潔な利用案内、各 README は英語の詳細な技術資料として維持します。過去の設定例・検証記録と現行の既定値を区別し、実行手順は章ごとの動作確認を経て確定します。

<a id="section-2"></a>

## 第2章　クイックスタート：1年分のサンプル

### 2.0 Python環境の準備

Benchmark_v2は、Pythonを使用して観測データの変換、モデル出力の抽出、精度評価、結果の可視化を行います。実行にはPython 3.10以降と必要なPythonパッケージが必要です。

Conda（Miniforgeなど）を使用して専用のPython環境を作成することを推奨します。

```bash
conda create -n benchmark python=3.11
conda activate benchmark
```

リポジトリのトップディレクトリで以下を実行すると、`requirements.txt`に記載された必要なパッケージがインストールされます。

```bash
bash s00-python_setup.sh
```

この操作は初回セットアップ時に一度実行すれば十分です。環境構築後は、ベンチマークの各処理を実行する前にConda環境を有効化してください。

```bash
conda activate benchmark
```

既に適切なPython環境が用意されている場合は、新たに環境を作成する必要はありません。

### 2.1 観測データの準備（Observation）

以下は現行ソースと同梱ファイルを照合した手順です。本節の作成時には変換・描画を再実行していません。コマンドはリポジトリのトップディレクトリから、2.0で準備した環境を有効にして実行します。各スクリプトの設定は冒頭の `USER SETTINGS` で編集します。

#### 2.1.0 GRDC_dummy観測データの概要

`GRDC_dummy` は、GRDC形式の日河川流量を使って処理のつながりを確認するサンプルです。1年分のモデル評価は1990年を想定していますが、観測変換では元ファイルにある全期間を保持します。公開用には合成・ダミー流量として配布する予定です。**現在の同梱ファイルには実際のGRDC観測値が含まれており、公開配布前に置き換える必要があります。**

入力と変換後のデータは、`observation/sample_discharge/GRDC_dummy/` 以下で分けて保存します。

| ファイル・ディレクトリ | 役割 |
| --- | --- |
| `GRDC_MERIT_v400.xlsx` | 元の地点カタログ。任意のs11で地点一覧を作るための入力 |
| `Station_List.csv` | s11の出力。現在は5,921地点を含み、100地点のサンプル選択とは別の一覧 |
| `stations_selected.csv` | s12が既定で読む100地点の入力リスト |
| `raw_day/` | 変換前のGRDC形式の日流量テキスト |
| `processed/` | 標準化した観測時系列と地点情報。後続処理の観測入力の基準 |

地点一覧を新規作成する場合は **s11 → s12 → s13**、既存の入力リストを利用する場合は **s12 → s13** と進めます。3つのサンプルスクリプトは既定で `OVERWRITE=true` のため、再実行すると各処理が所有する出力を置き換えます。既存出力を保持する場合は実行前に `false` に変更してください。元の観測ファイルは書き換えません。

#### 2.1.1 地点一覧の準備（任意）

変換対象を指定する適切な地点リストが既にあれば、この処理は不要です。Excelカタログから新たに一覧を作る場合に実行します。

```bash
bash observation/s11-GRDC_dummy_station_list.sh
```

既定では `GRDC_MERIT_v400.xlsx` の `Sheet1` を読みます。1行目が見出し、3行目以降がデータです。使用する列は次のとおりで、列番号はスクリプトから変更できます。

| 区分 | 既定の元列（1始まり） |
| --- | --- |
| 必須の対応付け | ID＝1、MERIT緯度＝2、経度＝3、面積＝4、地点名＝8 |
| 任意の対応付け | 河川名＝7、国＝9、GRDC緯度＝10、経度＝11、面積＝12 |

同じサンプルディレクトリに `Station_List.csv` と `Station_List_metadata.json` を出力します。CSVの先頭は `station_id,latitude,longitude,area_km2,station_name` で、ここでの座標・面積はMERITの情報です。元のGRDC座標・面積は `lat_GRDC,lon_GRDC,area_GRDC` として別に保持されます。JSONには元カタログ、列の対応、件数などを記録します。Excelの読込みには `openpyxl` が必要です。

終了時の地点数と出力ファイルを確認してください。**s11を実行しても、s12の入力は自動では切り替わりません。** s12は既定で100地点の `stations_selected.csv` を使います。新しい一覧を使う場合だけ、s12の `STATION_LIST_FILE` または `STATION_LIST` を変更してください。全5,921地点の一覧を指定すると、同梱の100地点選択とは処理対象が変わります。

#### 2.1.2 観測データの変換（必須）

GRDC形式のテキストを、後続処理で読み込める共通形式へ変換します。

```bash
bash observation/s12-GRDC_dummy_convert.sh
```

既定では `stations_selected.csv` のID順に、`raw_day/<station_id>_Q_Day.Cmd.txt` を読みます。CSVのIDは文字列として扱います。変換対象の原データが持つ最初の日から最後の日までを、日単位の共通軸に格納します。**1990年だけに切り詰める設定はなく、モデルの1年評価期間とは独立しています。**

GRDCの欠測値（通常 `-999.000`）を欠測へ変換し、データがない日も欠測のままにします。ゼロ流量は保持し、補間は行いません。欠測以外の負値も変換時に自動除外しません。現在は100地点のうち99地点の原ファイルがあり、欠けている1地点も全欠測の列として残ります。原データが全くない場合は変換できません。

出力先は次のとおりです。

```text
observation/sample_discharge/GRDC_dummy/processed/
├── discharge.nc   # 日流量の時系列
├── stations.csv   # 標準化した地点情報
└── metadata.yaml  # 製品・処理・欠測規則・利用条件など
```

`discharge.nc` の流量変数は **`discharge(time, station)`**、型はfloat32、単位は `m3 s-1` です。`time` は元の暦日ラベル（proleptic Gregorian）、`station_id(station)` は元のID文字列です。`latitude`・`longitude` は度、`area_km2` はkm²です。欠測はNetCDFの `_FillValue` として保存され、通常のxarray読込みではNaNになります。

`stations.csv` は同じID・同じ並び順で、地点名、座標、流域面積、記録期間、件数、出典などを保存します。原ファイルがある地点の基本情報はGRDC原ヘッダーに由来し、入力カタログのMERIT情報で上書きしません。入力リストの情報は別に保存され、原ファイルがない地点の補完元も区別されます。**入力カタログと `processed/stations.csv` は交換可能ではありません。** 現行のMatchup、IMI、ハイドログラフの既定設定は、この標準化後の地点情報を参照します。

正常終了メッセージと3ファイルの存在を確認し、次の読込み例で地点数・期間・変数を確認できます。

```bash
python - <<'PY'
import xarray as xr
with xr.open_dataset("observation/sample_discharge/GRDC_dummy/processed/discharge.nc") as ds:
    print(ds.sizes)  # 同梱の入力リストでは station: 100
    print(ds.time.values[[0, -1]])
    print(ds["discharge"])
PY
```

欠損した原ファイルの警告は、別地点への置換を意味しません。対象IDと `stations.csv` の `raw_file_status` を確認してください。

#### 2.1.3 観測データの可視化（推奨）

観測地点の分布、データの利用可能性と流量を、4枚の地図で確認します。

```bash
bash observation/s13-GRDC_dummy_show_map.sh
```

入力は `processed/discharge.nc` と `processed/stations.csv` です。既定の設定は **Robinson図法、中央経度0度、1990–2010年（両端を含む）、2列×2行**です。`START_YEAR`・`END_YEAR` は観測診断の期間であり、1990年のモデル評価に合わせる必要はありません。

| 診断図 | 確認する内容 |
| --- | --- |
| 利用可能な観測年数 | 指定期間内の有限な日流量値の件数 ÷ 365.2425。連続した記録長とは異なる |
| 最初の有効観測年 | 指定期間内で最初にデータがある日（小数年） |
| 最後の有効観測年 | 指定期間内で最後にデータがある日（小数年） |
| 平均観測流量 | 指定期間内の有限な日流量値の平均（m³/s） |

この図は **CartopyとNatural Earthの地理背景**を使用します。CaMa-Floodのシミュレーション地図や `map/cama-flood/`・`map/visualization/` は不要です。`cartopy` は `requirements.txt` に含まれます。初回実行時はNatural Earthデータをダウンロードしてキャッシュすることがあるため、ネットワーク接続とキャッシュへの書込み権限を確認してください。

既定の出力は次の2ファイルです。

```text
observation/sample_discharge/GRDC_dummy/figures/
├── grdc_station_maps_1990_2010.png
└── grdc_station_maps_1990_2010_statistics.csv
```

正常終了メッセージに加え、PNGとCSVが実際に更新されたことを確認してください。

PNGで地点位置と色分布、欠測を示す赤い×を確認し、疑問のある地点はCSVの `n_valid_days`・`available_years`・最初／最後の有効年・平均流量を照合してください。ゼロ流量も観測として数えます。背景に不自然な線や帯がないかも確認します。

![GRDC_dummyの観測年数・最初と最後の有効観測年・平均流量の地図](observation/sample_discharge/GRDC_dummy/figures/grdc_station_maps_1990_2010.png)

*図2.1　GRDC_dummyの保存済み観測診断図（1990–2010年、100地点）。左上は利用可能な観測年数、右上は最初の有効観測年、左下は最後の有効観測年、右下は平均流量を示します。`N` は各診断値が有限な地点数で、観測年数には0年も含むため左上は100地点、残る3図は88地点です。赤い×は診断値が未定義の地点です。平均流量の正値には対数カラースケールを使用しています。本節への掲載にあたり図は再生成していません。*

### 2.2 地図データの準備（Map）

#### 2.2.0 地図データの概要

Benchmark_v2は、目的の異なる2種類の地図を使用します。

| 地図 | 用途 | 既定のディレクトリ |
| --- | --- | --- |
| 可視化用地図（`VIS_MAP`） | Metrics・Analysisの図で共通して使う地理背景 | `map/visualization/cama_glb_15min/` |
| モデル用地図（`MODEL_MAP`） | 観測地点に対応するモデル格子の特定と計算値の抽出 | `map/cama-flood/glb_15min/` |

**同梱サンプルと既定の長期間テストで使用する地図・割当表は準備済みです。通常のサンプル実行では、地図を新たに生成する必要はありません。** 長期間テストの既定設定も同じ`glb_15min`格子を使います。観測時系列やモデル計算結果の準備は、地図の準備とは別に行います。

2つの地図は独立して指定できます。シミュレーションの格子を変えても、比較図の地理背景を共通に保てます。サンプルでは各スクリプトの`USER SETTINGS`、本番では[共通設定](settings/README.md)を確認してください。`MODEL_MAP_DIR`と`VIS_MAP_DIR`の格子インデックスは交換して使えません。

#### 2.2.1 可視化用地図

既定の`VIS_MAP="cama_glb_15min"`には、以下のファイルが同梱されています。

```text
map/visualization/cama_glb_15min/
├── params.txt
├── nextxy.bin
├── nextxy.ctl
├── uparea.bin
├── uparea.ctl
├── subbasin.bin
├── subbasin.ctl
└── subbasin.json
```

`params.txt`は格子定義、`nextxy`は河川の接続、`uparea`は上流面積、`subbasin`は可視化用のサブ流域情報を保持します。Metrics・Analysisでは、これらを背景に、保存済みの地点別結果を緯度・経度で描画します。背景の格子がモデル格子と同じである必要はなく、この表示のためのモデル出力の再格子化は行いません。

**2.1.3の観測可用性図はCartopy/Natural Earthを直接利用するため、この地図もモデル用地図も不要です。**

#### 2.2.2 サブ流域の作成（任意）

サブ流域は、河川網を流域単位の背景として表示するために使用します。同梱の`subbasin.bin`・`subbasin.ctl`・`subbasin.json`を利用する場合は、この手順を飛ばしてください。

別の可視化用地図や分割設定で作成する場合に限り、`map/s11-subbasin_map.sh`冒頭の設定を確認して実行します。

```bash
bash map/s11-subbasin_map.sh
```

既定では`VIS_MAP="cama_glb_15min"`のディレクトリから`params.txt`、`nextxy.bin/.ctl`、`uparea.bin/.ctl`を読みます。主な設定は`SPLIT_THRESHOLD_KM2=10000`と`INDEPENDENT_MIN_UPAREA_KM2=2000`です。分割条件と各閾値の意味は[Mapの技術ガイド](map/README.md)を参照してください。

出力は同じ可視化用ディレクトリ内の`subbasin.bin`・`subbasin.ctl`・`subbasin.json`です。図はその下の`figure/subbasin_outlet_area.png`と`figure/subbasin_ids.png`に保存されます。**現在のシェルの既定値は`OVERWRITE=true`なので、実行すると既存のマスク・関連メタデータと図を置き換えます。** 既存ファイルを保持する場合は`OVERWRITE=false`または`--overwrite false`を指定してください。本節の作成時には再生成を行っていません。

#### 2.2.3 CaMa-Flood用地図と観測地点の割当

Matchupでモデル流量を抽出するには、観測地点とシミュレーションの河川格子を対応付ける割当表が必要です。既定の`MODEL_MAP="glb_15min"`は`map/cama-flood/glb_15min/`を使います。ここには`GRDC_alloc.txt`、格子を確認する`params.txt`・`mapdim.txt`、元の河川網・上流面積などが同梱されています。

`GRDC_alloc.txt`は、観測地点IDに対応するCaMa-Flood格子を指定します。**この表は実際のシミュレーション格子と一致している必要があります。** 別解像度・別河川網の表を同じファイル名で流用したり、可視化用地図の格子番号を抽出に使ったりしないでください。同梱サンプルには必要な表があり、同じ格子と既存の割当対象を使う場合は再作成不要です。

Matchupの観測地点IDと座標は、2.1.2で標準化した`processed/stations.csv`から読みます。IDで割当表を照合し、モデルの抽出セルは表の格子インデックスから取得します。標準化した観測地点の座標・流域面積と、MERIT Hydroやモデル格子側の情報は区別します。表にないIDは警告され、抽出対象から外れて地点サマリーに理由が記録されます。割当行があることと、有効な計算流量が得られることも区別して確認してください。

独自格子や既存表にない地点を準備する場合は、外部ツール**AllocRiverGauge**で割当を作成・確認します。詳しい準備・実行方法は[AllocRiverGaugeマニュアル](legacy/AllocRiverGauge/doc/Manual.md)と[CaMa-Floodの参照資料](legacy/CaMa-Flood_v4/README.md)を参照してください。これらは参照用の上流コードです。


### 2.3 モデル出力の準備（Models）

#### 2.3.0 概要とサンプルデータの入手

現在のBenchmark_v2はCaMa-Floodの計算結果を対象とし、**CTL付きGrADSバイナリ、または仕様に合うNetCDFのどちらかを準備します。NetCDFへの変換は任意です。** モデル計算そのものはBenchmark_v2の外で行います。

**容量が大きいため、モデル出力の`.bin`・`.nc`はGitHubリポジトリに含まれません。** 同梱のCTLやディレクトリだけでは、計算流量を読み込めません。利用者は自分のCaMa-Flood出力を用意するか、別途配布される1年分のGrADSサンプルを取得します。

- サンプルデータ配布（Dropbox）(https://www.dropbox.com/scl/fo/0ddm1b3sn9wi9z9a1zrsm/ABmsnldd8sUTNDWE7Ozb5Gk?rlkey=zxztlqrws3iiz8bpxnnx5d33c&st=kbya116z&dl=0)
- パスワード：`bench_v2`

配布サンプルの想定年は1990年です。取得後にファイル名・対象年・配置を確認してください。GitやPython環境のセットアップでは自動取得されません。

#### 2.3.1 出力形式とディレクトリ構成

データセットの下に実験別のディレクトリを配置します。現在のローカル配置を確認した構成例は次のとおりです。これはDropboxアーカイブの内容確認を意味しません。

```text
models/
├── sample_cmf_v430_bin/       # 元のGrADSバイナリ
│   ├── glb_15min_full/
│   │   ├── outflw1990.bin
│   │   ├── outflw.ctl
│   │   ├── sfcelv1990.bin
│   │   └── sfcelv.ctl
│   ├── glb_15min_kine/        # 同じ命名
│   └── glb_15min_nofld/       # 同じ命名
└── sample_cmf_v430/           # 標準化したNetCDFを使う場合
    ├── glb_15min_full/
    │   ├── o_outflw1990.nc
    │   └── o_sfcelv1990.nc
    ├── glb_15min_kine/        # 同じ命名
    └── glb_15min_nofld/       # 同じ命名
```

取得したデータは、実験ディレクトリがこの階層に来るよう配置します。`outflw`は流量、`sfcelv`は水面標高です。現在のMatchupの抽出対象は流量`outflw`で、`sfcelv`を変換しても水位評価まで実装済みになるわけではありません。

出力格子は、2.2の`map/cama-flood/glb_15min/`の格子定義・割当表と一致する必要があります。可視化用地図を格子確認に使わないでください。

#### 2.3.2 GrADS CTLの作成

GrADSバイナリには、データの配置を説明するCTLが必要です。適切な`outflw.ctl`・`sfcelv.ctl`が既にあれば作成し直す必要はありません。ない場合や記述を修正する場合は、冒頭の`USER SETTINGS`を実際の出力に合わせてから実行します。

```bash
bash models/s01-generate_ctl.sh
```

既定では`sample_cmf_v430_bin`のFull・Kine・NoFLDの3実験について、`outflw`と`sfcelv`のCTLを作ります。期間は`START_DATE="1990-01-01"`〜`END_DATE="1990-12-31"`、間隔は`1dy`です。`MODEL_MAP_DIR`の格子定義を読み、各実験内の`outflw.ctl`・`sfcelv.ctl`へ出力します。

CTLには格子寸法、ファイル名・年別テンプレート、変数、float32のデータ配置・バイト順、欠測値、開始時刻・時間間隔・レコード数を記述します。既定の`ENDIAN="little"`、`YREV=true`、`UNDEF="1.e20"`、`BINARY_TEMPLATE="%VAR%%y4.bin"`が自分の出力に合うか確認してください。これらの設定や出力時刻の意味を、スクリプトがバイナリから自動推定するわけではありません。

**`OVERWRITE=true`が既定なので、実行すると既存のCTLを置き換えます。** また、`VALIDATE_BINARY=false`が既定で、CTLの作成成功だけではバイナリの存在・サイズは保証されません。`true`にすると、作成するCTLの全期間に対応するファイルの存在とサイズも検査します。

終了メッセージと各実験のCTLの存在を確認します。例えば、次で記述を表示できます。

```bash
head -n 12 models/sample_cmf_v430_bin/glb_15min_full/outflw.ctl
```

現在Gitにある6つのCTLは、1990–2020年の11,323レコードを記述しています。一方、s01の既定値で新規作成するCTLは1990年の365レコードです。**CTLに長期間が記載されていても、その全期間のデータが配布・配置されているとは限りません。** 年別テンプレートの1990年分だけを処理する場合は`YEARS=(1990)`を指定し、その年の実ファイルを用意します。

#### 2.3.3 GrADSからNetCDFへの変換（任意）

MatchupはCTL付きGrADSから直接抽出できるため、変換は必須ではありません。独立したデータ確認や他の解析で格子NetCDFを使いたい場合に実行します。

```bash
bash models/s02-convert_grads_to_netcdf.sh
```

既定の入力は`models/sample_cmf_v430_bin/`、出力は`models/sample_cmf_v430/`です。Full・Kine・NoFLDの順に`outflw`と`sfcelv`を、`YEARS=(1990)`で変換します。各入力実験の`<変数名>.ctl`が必要です。流量だけを用意した場合は`VARIABLE="outflw"`に変更してください。

出力名は年別の`o_outflw1990.nc`・`o_sfcelv1990.nc`です。`COMPRESSION=4`、年別ジョブの上限は`MAX_JOBS=4`が既定です。既存の同名NetCDFがあると停止するため、仕様に合う既存NetCDFを使う場合は再変換不要です。詳細は[Modelsの技術ガイド](models/README.md)を参照してください。

時刻規約は実際のCaMa-Flood出力に合わせます。

| `TIME_CONVENTION` | 変換時の扱い |
| --- | --- |
| `cama-end`（既定） | CTLの各日ラベルに1日を加え、日区間の終端時刻として保存 |
| `ctl` | CTLのTDEF時刻をそのまま保存 |

例えば、1990年の1月1日〜12月31日のラベルを`cama-end`で変換すると、NetCDFの時刻は**1990年1月2日〜1991年1月1日**になります。ファイル名は元ラベルの年に従い`o_outflw1990.nc`のままです。流量値の並びを1日ずらす操作ではありません。

CTLが既に目的の終端時刻を表している場合は、`ctl`を選んで重複した加算を避けます。MatchupのGrADS直接読込みも同じ規約を使い、NetCDF読込みでは保存済み時刻を保持します。後続の日流量評価では、明示された`cama-end`時刻から1日を引いて観測の暦日と対応させ、`ctl`では日付ラベルをそのまま使います。独自のCTLが既に終端時刻を表す場合も、`ctl`という指定だけで評価側がそれを自動判定・補正するわけではありません。実際に比較する日の意味を確認し、保存済みNetCDFへ手作業でさらに時刻を加算しないでください。

#### 2.3.4 データの確認とMatchupへの準備

3実験それぞれに必要な流量ファイルがあることを確認します。GrADSを使う場合の例です。

```bash
for experiment in glb_15min_full glb_15min_kine glb_15min_nofld; do
  ls "models/sample_cmf_v430_bin/${experiment}/outflw.ctl" \
     "models/sample_cmf_v430_bin/${experiment}/outflw1990.bin"
done
```

CTLの格子・バイト順・欠測値・期間と実ファイルが対応している必要があります。変換やMatchupは、使用するファイルのサイズと格子・時刻情報を検査します。ファイル名の存在だけで内容が正しいと判断しないでください。

NetCDFを使う場合は、例えば次でメタデータを確認できます。

```bash
python - <<'PYMODEL'
import xarray as xr
path = "models/sample_cmf_v430/glb_15min_full/o_outflw1990.nc"
with xr.open_dataset(path) as ds:
    print(ds.sizes)
    print(ds["outflw"].dims, ds["outflw"].dtype, ds["outflw"].attrs)
    print(ds.time.values[[0, -1]])
    print(ds.attrs.get("time_stamp_convention"))
PYMODEL
```

`outflw(time, lat, lon)`がfloat32、単位が`m3/s`、`cell_method="time: mean"`で、`lat`・`lon`・`time`があることを確認します。変換後の緯度は北から南の順です。既定の`glb_15min`は1440×720格子で、1990年分は365レコードです。時刻と`time_stamp_convention`を、使用する元データ・評価期間と合わせて確認してください。ローカルの6つのNetCDFでは、この年のレコード数と`cama-end`の時刻をメタデータから確認しました。流量値の一致検証や変換の再実行は本節では行っていません。

次はMatchupで、2.1の標準化した観測地点情報と2.2の割当表を用いてモデル流量を地点ごとに抽出します。GrADSを選ぶ場合はMatchup側を`MODEL_FORMAT="grads"`・`DATASET="sample_cmf_v430_bin"`、NetCDFを選ぶ場合は`MODEL_FORMAT="netcdf"`・`DATASET="sample_cmf_v430"`とします。詳細な抽出手順は次節で扱います。

### 2.4 モデル流量の地点抽出（Matchup）

#### 2.4.0 Matchupの概要

Matchupは、CaMa-Floodの格子出力から観測地点に対応する**モデル流量を空間的に抽出する処理**です。2.1の標準化した地点情報、2.2のモデル用地図・割当表、2.3のモデル出力を使います。この段階の観測入力は地点メタデータであり、観測流量との日付対応や精度評価は後続のMetricsで行います。

#### 2.4.1 入力と設定

サンプルの入力・出力先は`matchup/s11-GRDC_dummy_extract.sh`冒頭の`USER SETTINGS`で変更します。既定の主な設定は次のとおりです。

| 設定 | 既定値・意味 |
| --- | --- |
| `DATASET`・`MODEL_FORMAT` | `sample_cmf_v430`・`netcdf`：標準化したモデルNetCDFを読む |
| `EXPERIMENT` | `glb_15min_full glb_15min_kine glb_15min_nofld`：空白区切りの3実験 |
| `OBS_PRODUCT` | `GRDC_dummy`：観測製品と出力ファイルの接頭辞 |
| `MODEL_MAP` | `glb_15min`：シミュレーションに対応するモデル用地図 |
| `VARIABLE` | `outflw`：現在の抽出対象は流量のみ |
| `YEARS` | `(1990)`：対象のモデル日付ラベルの年。観測の利用可能期間とは別 |

必要なファイルは次のとおりです。

| 入力 | 既定の参照先・役割 |
| --- | --- |
| 地点メタデータ（`STATION_LIST`） | `observation/sample_discharge/GRDC_dummy/processed/stations.csv`。s12の標準化後の情報を使う |
| 割当表（`ALLOCATION_TABLE`） | `map/cama-flood/glb_15min/GRDC_alloc.txt`。地点IDとモデル格子の対応 |
| 格子定義（`MODEL_MAP_PARAMS`） | 同じモデル用ディレクトリの`params.txt`と隣接する`mapdim.txt` |
| モデル出力（`MODEL_OUTPUT_ROOT`） | `models/<DATASET>/<EXPERIMENT>/`以下のNetCDFまたはCTL付きGrADS |

`MODEL_MAP_DIR`、`MODEL_OUTPUT_ROOT`、`MATCHUP_OUTPUT_ROOT`や各入力ファイルのパスは、別の保存先を使う場合に変更できます。モデル用地図は**`map/cama-flood/`側**を使います。`map/visualization/`の背景地図はMatchupの入力ではありません。

NetCDFでは各実験の`o_outflw1990.nc`を読みます。GrADSから直接抽出する場合は、2.3と同じバイナリ配置に対して、主に次を変更します。

```bash
DATASET="sample_cmf_v430_bin"
MODEL_FORMAT="grads"
CTL_FILE="outflw.ctl"
```

GrADSには実データと一致するCTLと、2.3で確認した`TIME_CONVENTION`が必要です。NetCDFでは保存済みの時刻を使います。どちらも、対象年のファイルと格子が2.2のモデル用地図に一致している必要があります。

地点CSVでは`station_id`・`latitude`・`longitude`が必要です。IDは文字列として扱われ、先頭の0を保持して割当表の`ID`と照合します。割当表は2.2で説明した既存の14列形式で、抽出には`ix1,iy1,ix2,iy2`を使います。番号は1始まり、`ix`は西から東、`iy`は北から南です。2格子が指定されている場合は両セルの流量を合計します。地点の緯度・経度は標準化したCSVの値を保持します。

IDの空欄・不正・重複や、対象地点の範囲外の割当番号などはエラーになります。割当表にないIDは警告され、抽出NetCDFから除外されますが、地点サマリーCSVには残ります。地点座標が欠測の場合は警告した上で保持され、セルの抽出には割当表を使います。観測の欠測率などによる地点選択は、この処理では行いません。

#### 2.4.2 実行と出力の確認

入力と設定を確認した後、リポジトリのトップディレクトリから実行します。

```bash
bash matchup/s11-GRDC_dummy_extract.sh
```

既定では3実験を順番に処理し、1990年分の流量を抽出します。**`OVERWRITE=true`が既定のため、同じ観測製品の既存成果物を置き換えます。** 保持する場合は実行前に`false`へ変更してください。

NetCDF入力の既定設定での出力は次のとおりです。

```text
matchup/sample_cmf_v430/
├── glb_15min_full/
│   ├── GRDC_dummy_discharge.nc
│   └── GRDC_dummy_station_summary.csv
├── glb_15min_kine/             # 同じ出力名
└── glb_15min_nofld/            # 同じ出力名
```

出力先の基本形は`matchup/<DATASET>/<EXPERIMENT>/`です。GrADS用に`DATASET`を`sample_cmf_v430_bin`へ変えた場合は、出力も`matchup/sample_cmf_v430_bin/`側になります。

NetCDFの主変数は、抽出したモデル流量**`discharge(time, station)`**（float32、`m3/s`）です。`station_id`、地点の`latitude`・`longitude`、元の割当番号`ix1/iy1/ix2/iy2`と時刻規約も保存します。地点は割当済みのものを入力CSVの順に並べます。モデル流量の欠測は欠測として保持します。

地点サマリーCSVは、未割当を含む入力全地点を元の順序で保持します。`matchup_status`が`extracted`なら抽出対象、`missing_allocation`なら未割当です。`matchup_exclusion_reason`、`matchup_n_records`、`matchup_n_valid`を確認してください。**`extracted`でも全日有効とは限りません。** これらはモデル側の抽出件数で、観測との有効な比較日数ではありません。

地点別テキストが必要な場合は`WRITE_STATION_TEXT=true`にすると、同じ実験内の`GRDC_dummy/<station_id>.txt`に出力します。既定値は`false`なので、通常のサンプル実行ではNetCDFとCSVのみです。

最後の`All requested extractions completed.`だけでなく、3実験それぞれの終了メッセージ、要求・割当・除外地点数と出力を確認します。保存済み成果物を読み取る確認例です。

```bash
python - <<'PYMATCHUP'
from pathlib import Path
import pandas as pd
import xarray as xr
root = Path("matchup/sample_cmf_v430")  # DATASETを変更した場合は合わせる
for experiment in ("glb_15min_full", "glb_15min_kine", "glb_15min_nofld"):
    base = root / experiment
    table = pd.read_csv(base / "GRDC_dummy_station_summary.csv", dtype={"station_id": "string"})
    allocated_ids = table.loc[table["matchup_status"] == "extracted", "station_id"].tolist()
    print(experiment, "要求地点数:", len(table))
    print(table["matchup_status"].value_counts().to_dict())
    print("有効モデル値の件数:", table["matchup_n_valid"].agg(["min", "max"]).to_dict())
    with xr.open_dataset(base / "GRDC_dummy_discharge.nc") as ds:
        assert ds["station_id"].values.astype(str).tolist() == allocated_ids
        print(dict(ds.sizes), ds["discharge"].dims, ds["discharge"].attrs.get("units"))
        print(ds.time.values[[0, -1]], ds.attrs.get("time_stamp_convention"))
PYMATCHUP
```

地点数の違いがあればサマリーの未割当行を調べ、入力CSV・割当表と照合します。出力ファイルの存在だけで全地点の抽出や値の正しさを判断しないでください。詳細な入出力仕様は[Matchupの技術ガイド](matchup/README.md)を参照してください。抽出した流量は、次のMetricsで観測と日付を対応させて評価します。

### 2.5 Metrics：日流量の精度評価

#### 2.5.0 この節の流れ

Metricsは、Observationの観測流量と、2.4で抽出した地点別モデル流量を地点ID・日付で対応させて評価します。次の順に実行してください。

| 順序 | 処理 | スクリプト |
| --- | --- | --- |
| 1 | 観測に対する地点別指標の計算 | `metrics/s11-GRDC_dummy_daily.sh` |
| 2 | 基準実験に対するImprovement Index（IMI）の計算 | `metrics/s12-GRDC_dummy_improvement.sh` |
| 3 | 地点別ハイドログラフの作成 | `metrics/s13-GRDC_dummy_hydrograph.sh` |
| 4 | 指標・IMIの地理分布図の作成 | `metrics/s14-GRDC_dummy_map.sh` |

s11・s12が評価値を計算し、s13・s14は保存済みの評価値を可視化します。s13では曲線を描くため観測・モデル時系列も読みますが、指標やIMIは再計算しません。

以下はリポジトリのトップディレクトリでPython環境を有効化して実行します。各スクリプト冒頭の設定を確認してください。**いずれも`OVERWRITE=true`が既定です。** 同じ出力先の結果を保持する場合は、実行前に`false`へ変更します。

#### 2.5.1 地点別指標の計算

観測の標準化済み`discharge.nc`・`stations.csv`と、各実験のMatchup NetCDFを入力します。地点情報は2.1のs12が生成した`processed/stations.csv`を使います。

| 設定・入力 | サンプルの既定値 |
| --- | --- |
| `DATASET` / `OBS_PRODUCT` | `sample_cmf_v430` / `GRDC_dummy` |
| `EXPERIMENT` | `glb_15min_full glb_15min_kine glb_15min_nofld` |
| `START_DATE` / `END_DATE` | `1990-01-01` / `1990-12-31`（両端を含む物理的な流量の日付） |
| 観測 | `observation/sample_discharge/GRDC_dummy/processed/discharge.nc`、同じ場所の`stations.csv` |
| モデル | `matchup/sample_cmf_v430/<EXPERIMENT>/GRDC_dummy_discharge.nc` |
| 出力 | `metrics/sample_cmf_v430/<EXPERIMENT>/` |

```bash
bash metrics/s11-GRDC_dummy_daily.sh
```

2.3・2.4の`cama-end`時刻規約を反映して観測と日付を合わせ、有効な観測・モデルの組から14種類の指標を計算します。利用者がNetCDFの時刻を追加でずらす必要はありません。主な指標の読み方は次のとおりです。

| 指標（保存列名） | 基本的な意味 |
| --- | --- |
| NSE（`NS`） | 観測平均を基準にした再現性。1が最良、0は観測平均を一定値として用いた場合と同等、負値はそれより誤差が大きい。 |
| KGE（`kge`） | 相関・変動の大きさ・平均流量の一致をまとめた指標。1に近いほどよい。 |
| Bias（`bias`） | モデル−観測の平均（m³/s）。0が最良で、正は過大、負は過小。 |
| RMSE（`rmse`） | 二乗誤差に基づく誤差の大きさ（m³/s）。0に近いほどよい。 |

各実験に`GRDC_dummy_daily_metrics.csv`と`GRDC_dummy_daily_metrics.nc`を出力します。CSVには地点ID、期間、有効比較日数、指標、`status`・`reason`を保存し、NetCDFにも同じ地点別結果と定義・出典を記録します。対応済み時系列の追加出力は既定では無効です。

3実験の完了メッセージと出力を確認したうえで、CSVの`start_date`・`end_date`、`n_valid_pairs`、`status`・`reason`を確認します。読み取りだけを行う例です。

```bash
python - <<'PYMETRICS'
from pathlib import Path
import pandas as pd
for experiment in ("glb_15min_full", "glb_15min_kine", "glb_15min_nofld"):
    path = Path("metrics/sample_cmf_v430") / experiment / "GRDC_dummy_daily_metrics.csv"
    table = pd.read_csv(path, dtype={"station_id": "string"})
    print(experiment, "地点数:", len(table))
    print(table[["start_date", "end_date"]].drop_duplicates())
    print(table["status"].value_counts().to_dict())
    print(table[["station_id", "n_valid_pairs", "NS", "kge", "reason"]].head())
PYMETRICS
```

サンプルの要求100地点は、欠測地点も含めて保持します。100行あっても全地点で評価できたとは限りません。比較日がない地点や指標が未定義の地点はNaNと理由を確認してください。GrADS抽出用に`DATASET`を変えた場合は、この節以降の入力・出力先も同じデータセットへ合わせます。

#### 2.5.2 Improvement Indexの計算

s11の保存済み指標を読み、**基準`BASELINE="glb_15min_kine"`に対する比較`COMPARE="glb_15min_full glb_15min_nofld"`**のIMIを計算します。CSVと同名のNetCDFが両方必要です。評価期間はs11の結果から読み取り、実験間で一致することを確認します。

```bash
bash metrics/s12-GRDC_dummy_improvement.sh
```

現在の実装では、指標ごとの性能スコアが基準から最適値へ近づいた割合をIMIとします。**正は改善、0は変化なし、負は悪化、1は最適値への到達**です。NSE・KGEなどは符号を保って用い、相対誤差にはLegacy由来のスコア変換を適用します。生のBias・RMSEのIMIは未対応で、基準が最適値の場合や元指標が欠測の場合などもNaNになります。

出力先は`metrics/sample_cmf_v430/comparison/GRDC_dummy_daily/`です。

```text
glb_15min_full_vs_glb_15min_kine.csv
glb_15min_full_vs_glb_15min_kine.nc
glb_15min_nofld_vs_glb_15min_kine.csv
glb_15min_nofld_vs_glb_15min_kine.nc
```

CSVの`baseline_experiment`・`comparison_experiment`、期間、`NS_imi`・`kge_imi`と対応する`*_imi_status`を確認します。各実験の有効比較日数も確認してください。日数が同じでも有効日が同一とは保証されず、s12では共通日に絞った再計算は行いません。定義とLegacy・論文の規約の違いは[Metricsの技術ガイド](metrics/README.md#scientific-definition-and-transformation-profile)を参照してください。

#### 2.5.3 ハイドログラフの作成

```bash
bash metrics/s13-GRDC_dummy_hydrograph.sh
```

観測と各実験の時系列を地点ごとに重ね、保存済みの指標・IMIを併記したPDFを作成します。`DATASET`、`BASELINE`・`COMPARE`と`START_DATE`・`END_DATE`をs11・s12に合わせます。既定では6地点／ページ、流域面積の降順（`SORT_BY="area"`、`SORT_ORDER="desc"`）です。指標順に見る場合は`SORT_BY="nse"`などとし、`SORT_EXPERIMENT`に対象実験名を指定します。

既定では流域面積クラス別に、`metrics/sample_cmf_v430/hydrograph/detail/`へ詳細図、`overview/`へ概観図を保存します。1年サンプルでは詳細期間は観測が条件を満たす場合に1年へフォールバックし、概観図も利用可能な評価期間内だけを描きます。表示期間を変えても、指標・IMIは評価期間全体の保存値のままです。

PDF名には製品・評価年・実験・並び順などの設定とハッシュが入り、末尾は`_<area_class>_part001.pdf`などになります。正確なPDF名は、同じ`hydrograph/`内の`*_hydrograph_pdf_index.csv`に記録されます。`*_hydrograph_period_selection.csv`には地点ごとの表示期間と選択理由を記録します。

索引の`pdf_filename`からPDFを開き、地点名・実験名、観測と計算の季節変化やピーク、欠測区間を確認します。索引の地点数と期間選択CSVも確認し、曲線がない地点を除外済みと解釈しないでください。PDF結合には`pdfunite`（Poppler）が必要です。追加設定は[ハイドログラフの技術説明](metrics/README.md#area-classes-split-pdfs-and-parallel-rendering)を参照してください。

#### 2.5.4 指標・IMIの地理分布図の作成

```bash
bash metrics/s14-GRDC_dummy_map.sh
```

s11・s12の保存済み結果から、基準実験・比較実験の指標とIMIを地図上で比較します。`DATASET`・`BASELINE`・`COMPARE`を前の処理と合わせてください。背景は2.2で準備した共通可視化地図で、既定の`VIS_MAP="cama_glb_15min"`から`VIS_MAP_DIR=map/visualization/cama_glb_15min/`を参照します。モデル固有の`MODEL_MAP_DIR`は指定しません。

出力は`metrics/sample_cmf_v430/figure/GRDC_dummy_daily_global_metrics.pdf`と、設定・出典を記録する同名の`.json`です。PDFで指標名・実験名・凡例・表示地点数を確認し、再現性の低い地域や改善・悪化の分布を調べます。既定では実験間で共通に有効な地点を指標ごとに表示するため、地図の地点数は要求100地点より少なくなることがあります。空白や非表示を改善なしと解釈しないでください。

背景地図の場所や表示する指標を変更する場合はs14冒頭の設定を編集します。現在の既定Robinson表示にはPROJ実行ファイルが必要です。入力形式、依存関係、詳細設定は[Metricsの技術ガイド](metrics/README.md)を参照してください。

### 2.6 Analysis：ベンチマーク結果の集計と比較

#### 2.6.0 この節の流れ

Analysisは、保存済みの地点別Metrics・IMIを使い、観測地点全体での性能を集計して実験間を比較します。最初に非加重分析（s11）、次に流域面積クラスの寄与をそろえる加重分析（s12）を実行します。日流量や地点別Metricsは再計算しません。

この節でも評価期間は**1990年1月1日〜12月31日**、`DATASET="sample_cmf_v430"`、`OBS_PRODUCT="GRDC_dummy"`です。基準は`BASELINE="glb_15min_kine"`、比較は`COMPARISONS=("glb_15min_full" "glb_15min_nofld")`です。1年サンプルは処理と図の読み方の確認用であり、長期的なモデル順位の根拠にはしません。

必要な入力は2.1の標準化済み観測、2.4のMatchup、2.5の各実験のMetrics CSV／NetCDFと比較IMIです。s11の地点選択図には2.2の`map/visualization/cama_glb_15min/`を使います。Python環境には`requirements.txt`のSciPyなどが必要で、既定のRobinson表示にはPROJ実行ファイルも必要です。

各スクリプト冒頭の実験名・期間・入力先を前の処理とそろえ、リポジトリのトップディレクトリで実行します。出力先は共通して`analysis/sample_cmf_v430/GRDC_dummy_daily/`です。`METRICS_ROOT`・`IMPROVEMENT_ROOT`・`MATCHUP_ROOT`・`OUTPUT_DIR`が空なら既定パスを組み立てます。**両スクリプトとも`OVERWRITE=true`が既定**なので、既存結果を保持する場合は実行前に`false`へ変更してください。

#### 2.6.1 非加重ベンチマーク分析

```bash
bash analysis/s11-GRDC_dummy_unweighted.sh
```

観測の利用可能性で地点を選び、その選択を共有してスコア表、CDF、実験間散布図、流域面積別診断図を作成します。非加重スコア表は、各地点を等しく扱い、有効な地点別値の**中央値**を表示します。算術平均ではありません。

既定の`FILTER_MODE="missing_rate"`・`MAX_MISSING_FRAC=0.20`では、評価期間内の観測欠測率20%以下を選択します。1990年では365日中292日以上の有効観測が条件です。**`MIN_VALID_YEARS=2.0`は`FILTER_MODE="min_years"`の場合だけ適用され、既定の1年実行には適用されません。** `min_years`へ変更して2年条件を維持すると、1年サンプルでは選択地点がなくなります。欠測率条件と年数条件は同時適用ではありません。

`STATION_SET_MODE="all_common"`が既定で、観測選択後に全実験で対応する地点を用います。観測の選択数、モデルとの対応数、指標ごとの有効数は別です。地点情報は標準化済み`processed/stations.csv`から取得します。

出力先を基準とした主なファイルは次のとおりです。

| ファイル | 確認する内容 |
| --- | --- |
| `station_selection.csv`、`station_selection_summary.json` | 全地点の`selected`・除外理由、期間、選択条件・件数。s12が再利用する。 |
| `score_table_summary_unweighted.csv`、同名の`_metadata.json` | 指標・実験・比較方法ごとの中央値と有効地点数。 |
| `figure/score_table_performance_summary_unweighted.pdf` | 非加重の性能・実験間比較表。 |
| `metrics_cdf_unweighted_summary.csv`、`figure/metrics_cdf_unweighted.pdf` | 性能分布、分位点と保存済みIMIによる比較。 |
| `figure/station_selection.pdf`、`metrics_scatter.pdf`、`metrics_by_area.pdf` | 選択地点、実験間対応、流域面積別の診断図。後二つも`figure/`内。 |

実行後は選択CSVの`selected`・`exclusion_reason`、スコア表の`n_stations`、各PDFを確認します。途中の処理が失敗した場合、それ以前の出力だけが残ることがあるため、ファイル1個の存在だけで全工程の完了と判断しないでください。以下の既存例では100地点中77地点が観測条件を満たしました。件数は入力に依存します。

![非加重の地点中央値による性能集計例](docs/figures/analysis_dummy_unweighted.png)

*図2.6-1　1990年サンプルの非加重スコア表。左は元指標の地点中央値、右はKINEを基準にしたFULL・NOFLDの比較です。各セルの`n`も確認します。元図：`analysis/sample_cmf_v430/GRDC_dummy_daily/figure/score_table_performance_summary_unweighted.pdf`の1ページ目。*

#### 2.6.2 流域面積クラスの寄与をそろえる加重分析

s11の完了後、同じ評価期間・実験設定で実行します。

```bash
bash analysis/s12-GRDC_dummy_weighted.sh
```

`STATION_SELECTION_FILE`・`STATION_SELECTION_SUMMARY`が空なら、同じ出力先の`station_selection.csv`・`station_selection_summary.json`を読みます。s11の観測選択と条件を引き継ぎ、選択をやり直しません。ただし、加重集計には面積の適格性と指標の有効性も必要なので、全セルが非加重と同数になるとは限りません。

`WEIGHT_MODE="area_class_balanced"`では、地点を流域面積クラスに分け、地点が多数あるクラスだけに集計が偏らないよう、**有効な地点がある各クラスの重みの合計を等しくします**。クラス内では各地点を等しく扱います。流域面積そのものに比例した重みではありません。既定の`AREA_SOURCE="grdc"`は選択CSVの`area_km2`を使い、モデル割当面積で補いません。

| クラス | 既定の面積範囲（km²） |
| --- | --- |
| A1 | 1,000以上〜10,000未満 |
| A2 | 10,000以上〜100,000未満 |
| A3 | 100,000以上〜1,000,000未満 |
| A4 | 1,000,000以上 |

面積不明・無効・1,000 km²未満の地点は加重集計から除き、理由を記録します。空のクラスは除いて重みをそろえ直し、指標・実験・比較ごとに有効な地点へ適用します。今回の既存例は77選択地点中76地点が面積条件を満たし、A1/A2/A3/A4は40/20/10/6地点です。

既定の`WEIGHT_AGGREGATION="both"`は、加重平均と加重中央値を別々に出力します。平均は極端な値の影響を受けやすく、中央値は重みを累積した50%の位置の値を示します。主な出力は同じ`analysis/sample_cmf_v430/GRDC_dummy_daily/`内です。

| ファイル | 内容 |
| --- | --- |
| `score_table_area_class_balanced_mean.csv`、`median.csv` | 加重平均・加重中央値。後者の正式名は`score_table_area_class_balanced_median.csv`。 |
| `figure/score_table_area_class_balanced_mean.pdf`、`figure/score_table_area_class_balanced_median.pdf` | 対応するスコア表。 |
| `metrics_cdf_area_class_balanced_summary.csv`、`figure/metrics_cdf_area_class_balanced.pdf` | 加重した性能・IMIの累積分布。 |
| `area_class_weights.csv`、`area_class_weight_summary.csv` | 面積適格性と除外理由、集計別のクラス数・地点数・重み。 |
| `score_table_area_class_balanced_metadata.json`、`metrics_cdf_area_class_balanced_metadata.json` | 定義・条件・実際の集計対象と出典。 |

まず選択JSONの期間・件数がs11と一致することを確認し、重み診断CSVの除外理由・クラス別件数、各表の`aggregation_method`・`n_stations`を確認します。選択CSVを手で書き換えて地点数を合わせないでください。

![面積クラスの重みをそろえた性能分布例](docs/figures/analysis_dummy_weighted_cdf.png)

*図2.6-2　面積クラスごとの寄与を等しくした性能CDF。縦軸は単純な地点数割合ではなく累積重みです。この例の各曲線は76地点です。元図：`analysis/sample_cmf_v430/GRDC_dummy_daily/figure/metrics_cdf_area_class_balanced.pdf`の1ページ目（元PDFの見出し配置も保持）。*

![面積クラスをそろえた加重平均と加重中央値の比較](docs/figures/analysis_dummy_weighted_mean_median.png)

*図2.6-3　上段が加重平均、下段が加重中央値。同じ入力でも極端な地点値の寄与により集計結果が変わります。元図：`analysis/sample_cmf_v430/GRDC_dummy_daily/figure/score_table_area_class_balanced_mean.pdf`・`score_table_area_class_balanced_median.pdf`の各1ページ目を、内容を変えず上下に配置しました。*

#### 2.6.3 結果の読み方

まずスコア表の元指標（Absolute score）でKINE・FULL・NOFLDを比べます。NSE・KGE・相関は大きいほど、誤差指標は0に近いほどよいという方向を確認してください。比較欄のC1は地点別の性能差、C2は最適値までの差に対する変化、C3は基準の地点分布に対する順位の比較です。地点ごとに計算してから集計するため、表の集計値同士を引いても比較欄にはなりません。

**スコア表のC2と、2.5で保存したIMIは別の規約です。** CDFの改善ページは保存済みIMIを使います。スコア表のC1は誤差行では負の表示値が改善、性能行では正が改善で、C2・C3は正が改善方向です。値の符号だけで全欄を同じように読まず、図の列名・注記・凡例を確認します。定義の詳細は[Analysisの技術ガイド](analysis/README.md#definitions-and-explicit-reference-differences)を参照してください。

CDFは、横軸の値以下の地点割合（加重版は重み割合）を示します。NSE・KGEでは右寄り、RMSEなどでは左寄りの分布が良好な傾向です。ただし表示範囲外の値も集計には残り、図の端で100%に達しない場合があります。中央値だけでなく分布の広がりと悪い側の裾も確認してください。

非加重と加重の違いは、地点数の多い面積クラスの影響をどの程度反映するかです。重み付けはモデル流量や地点別精度を改善する操作ではありません。少数地点のクラスの寄与が大きくなること、地域・面積クラス・欠測の偏り、指標ごとの有効地点数を確認し、1年分の順位を一般化しないでください。これで1年サンプルの一連の処理は終了です。

<a id="section-3"></a>

## 第3章　長期間テスト：約30年の評価

準備中。サンプル処理の確認後に作成します。

<a id="section-4"></a>

## 第4章　設定とトラブルシューティング

準備中。動作確認で得られた内容を反映します。
