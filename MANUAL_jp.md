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

### 文書の構成とAIを用いた開発支援

本書（`MANUAL.md`）は、人が処理の流れを理解し、必要な入力を準備して実行するためのチュートリアルです。各モジュールの`README.md`には、入出力の技術仕様、設定項目、アルゴリズム、制約などの詳細をまとめています。利用手順は本書、詳しい仕様は各READMEを参照してください。

AIコーディングエージェントは、これらの文書に加えてリポジトリ全体のソースコードや設定を参照し、エラーの原因調査、設定の調整、機能拡張を支援できます。質問や変更依頼では、対象の処理、使用する設定、エラーメッセージなどを伝えると、関連する実装と照合しやすくなります。

AIの提案が正しいとは限りません。変更を適用する際は、コードの確認と対象に応じたテストを行い、入出力や科学的な定義、計算結果への影響を検証してください。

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
├── map/            # 地図、格子割当、サブ流域情報
├── models/         # モデル格子データと形式変換
├── matchup/        # 観測地点に対応するモデル時系列
├── metrics/        # 地点別の指標・IMI・診断図
├── analysis/       # 地点選択・比較・集計
├── settings/       # 本番用の共通設定と製品別設定
├── docs/           # 開発状況・参考資料
├── legacy/         # 旧版と上流コードの参照用資料
└── tests/          # 自動検証用のコード
```

各モジュールの `scripts/` に処理コード、直下のシェルスクリプトに実行設定があります。モデルの格子データは `models/`、抽出した地点別データは `matchup/` に保存します。観測製品は `OBS_PRODUCT`、モデルデータのまとまりは `DATASET`、個々の計算実験は実験名で指定します。

観測サンプルは `observation/sample_discharge/`、本番用 GRDC は `observation/discharge/GRDC_2019/` に配置します。本マニュアルでは、**GRDC観測に由来する人工流量を使う、100地点の動作確認用サンプル `GRDC_dummy`** を使用します。原本は`raw_day/`に変更せず保持し、人工データは別の`dummy_raw/`に生成します。変換しても再配布条件がなくなるわけではありません。人工流量から得た指標は動作確認用であり、実観測に基づくモデル性能を示しません。

サンプルでも、元ファイルがない地点は欠測として保持します。変換処理は欠測流量を補間・生成しません。合成データへの置換は、この変換処理とは別に行う準備作業です。

GitHub のコードだけですべての入力がそろうとは限りません。モデルの格子バイナリ・NetCDF、本番観測などはローカルに用意します。

### 1.4 サンプル処理と長期間・本番処理

| 項目 | サンプル処理 | 長期間・本番処理 |
| --- | --- | --- |
| スクリプト接頭辞 | `s*.sh` | `t*.sh` |
| 観測製品 | `GRDC_dummy` | `GRDC_2019` |
| 主なモデルデータ名 | `sample_cmf_v430`（NetCDF）、`sample_cmf_v430_bin`（GrADS） | `test_cmf_v430`（NetCDF） |
| 現在の既定評価期間 | 1990年の1年間 | 1990–2020年の両端を含む31年間 |
| 主な設定方法 | 各スクリプトの `USER SETTINGS` を直接編集 | `settings/common.sh`、`settings/test_cmf-GRDC.sh` とスクリプトごとの設定 |

`settings/test_cmf-GRDC.sh`はCaMa-FloodとGRDCを組み合わせた本番実験の設定です。内部プロファイル名は`test_cmf-GRDC`ですが、観測製品名`GRDC_2019`や既存の`t*.sh`名は変わりません。

基準実験は `glb_15min_kine`、比較実験は `glb_15min_full` と `glb_15min_nofld` が既定です。基準実験と比較実験の役割は、指標の改善や相対比較の解釈に関わるため、一連の処理でそろえます。

スクリプトの番号は各モジュール内の手順を表します。同じ番号でも処理は異なり、番号だけで全体の実行順序を決めることはできません。例えば、観測の変換は `observation/s12-GRDC_dummy_convert.sh`、日流量の指標計算は `metrics/s11-GRDC_dummy_daily.sh` です。具体的なコマンドと順序は第2章・第3章で確認します。

モデルの元レコードの日付ラベルと、Metrics・Analysis の評価日付は区別します。前者と後者の関係は入力の時間規約で決まり、同じ文字列の期間を指定するだけでは日付の対応を保証しません。詳細な設定と日付の意味は [設定ガイド](settings/README.md) を参照してください。

### 1.5 詳細仕様と確認状況の参照先

本書は処理の目的と利用手順を説明します。入出力形式や制約の詳細は、[Observation](observation/README.md)、[Models](models/README.md)、[Matchup](matchup/README.md)、[Metrics](metrics/README.md)、[Analysis](analysis/README.md) の各ガイドを参照してください。過去の検証結果と未解決事項は [開発状況](docs/development_status.md) に記録されています。本書の各章を作成する際には、関連する README も実装と照合して更新します。本書は簡潔な利用案内、各 README は英語の詳細な技術資料として維持します。過去の設定例・検証記録と現行の既定値を区別し、実行手順は章ごとの動作確認を経て確定します。

<a id="section-2"></a>

## 第2章　クイックスタート：1年分のサンプル

1990年の`GRDC_dummy`とCaMa-Floodの3実験を使い、観測準備から結果の集計までを体験します。**仕組みを理解するため、以下の順に処理を確認することを推奨します。** s00は配布用サンプルの準備工程です。通常の利用者は提供済みの人工データを使い、その後の必要な処理から進めます。

評価する実験は`glb_15min_kine`（基準KINE）、`glb_15min_full`（FULL）、`glb_15min_nofld`（NOFLD）です。特記がない限り、冒頭の`USER SETTINGS`を確認し、リポジトリのトップディレクトリでコマンドを実行してください。

| 順序 | Shellスクリプト | 目的 | 主な出力 | 同梱データによる省略 |
| --- | --- | --- | --- | --- |
| 2.0 | `s00-python_setup.sh` | Pythonパッケージの準備 | 実行環境 | 適切な環境があれば可 |
| 2.1⓪ | `observation/s00-GRDC_dummy_generate.sh` | 許可された原本から人工流量を生成 | `dummy_raw/` | 対応するダミー／処理済みデータが提供されていれば可 |
| 2.1① | `observation/s11-GRDC_dummy_station_list.sh` | カタログから地点一覧を作成 | `Station_List.csv` | 可：一覧あり |
| 2.1② | `observation/s12-GRDC_dummy_convert.sh` | 観測を共通形式へ変換 | `processed/`の3ファイル | 可：処理済み観測あり |
| 2.1③ | `observation/s13-GRDC_dummy_show_map.sh` | 観測の分布・利用可能性を表示 | 観測診断PNG・CSV | 可：診断図あり |
| 2.2 | `map/s11-subbasin_map.sh` | 可視化用サブ流域を作成 | `subbasin.bin`・地図PNG | 可：必要な地図あり |
| 2.3① | `models/s01-generate_ctl.sh` | GrADSの記述ファイルを準備 | 変数別CTL | 可：CTLあり |
| 2.3② | `models/s02-convert_grads_to_netcdf.sh` | モデルバイナリをNetCDFへ変換 | 年別の格子NetCDF | 同梱Matchup利用、またはGrADS直接抽出なら可 |
| 2.4 | `matchup/s11-GRDC_dummy_extract.sh` | 観測地点のモデル流量を抽出 | 地点別NetCDF・サマリーCSV | 可：抽出済みデータあり |
| 2.5① | `metrics/s11-GRDC_dummy_daily.sh` | 地点別指標を計算 | Metrics CSV・NetCDF | 入力準備後に実行 |
| 2.5② | `metrics/s12-GRDC_dummy_improvement.sh` | KINEに対するIMIを計算 | 比較CSV・NetCDF | Metricsの後に実行 |
| 2.5③ | `metrics/s13-GRDC_dummy_hydrograph.sh` | 時系列を比較 | ハイドログラフPDF | 保存済みPDFを見る場合は可 |
| 2.5④ | `metrics/s14-GRDC_dummy_map.sh` | 性能の地理分布を表示 | 全球PDF・JSON | 保存済みPDFを見る場合は可 |
| 2.6① | `analysis/s11-GRDC_dummy_unweighted.sh` | 地点選択と非加重集計 | 選択表・スコア表・診断PDF | 保存済み結果を見る場合は可 |
| 2.6② | `analysis/s12-GRDC_dummy_weighted.sh` | 面積クラスをそろえて集計 | 加重平均・中央値表・CDF | 保存済み結果を見る場合は可 |

GitHubには観測入力・処理済み観測、モデル用地図、可視化用地図、格子割当表、**3実験の計算済みMatchup出力**を含みます。元の格子モデル出力は大容量のため含まず、別途ダウンロードします。同梱Matchupを使えば、モデル出力の取得・準備・抽出を省略して2.5のMetricsから進めます。

**再実行による上書きに注意してください。** 多くのサンプルスクリプトは`OVERWRITE=true`が既定で、配布済みの処理結果やCTL・サブ流域も置き換えます。保持したい成果物は退避するか、対応スクリプトを`OVERWRITE=false`にして再実行を省略してください。NetCDF変換は既存出力があると停止するため、既に変換済みならその出力を利用します。

### 2.0 Python環境の準備

Python 3.10以降を使います。初回はConda（Miniforgeなど）で専用環境を作成することを推奨します。

```bash
conda create -n benchmark python=3.11
conda activate benchmark
bash s00-python_setup.sh
```

既定のベンチマーク地図表示にはPROJ、ハイドログラフPDFの結合にはPopplerも必要です。Condaで用意する場合は次を実行します。

```bash
conda install -c conda-forge proj poppler
```

セットアップは初回のみです。以後は処理前に環境を有効化します。

```bash
conda activate benchmark
```

必要なパッケージ・実行ファイルがある環境を既に使用していれば、新規作成・再インストールは省略できます。

### 2.1 観測データの準備（Observation）

`GRDC_dummy`は、GRDC観測値を加工した動作確認用ダミーデータです。第3章で使う実観測の`GRDC_2019`とは区別してください。サンプルは1990年の1年間を対象とし、科学的なモデル性能評価には使用できません。

`observation/sample_discharge/GRDC_dummy/`内の役割は次のとおりです。

- `raw_day/`：元のGRDC観測。公開配布の対象としない原本です。
- `dummy_raw/`：s00で生成する人工日流量。
- `processed/`：s12で人工日流量を標準化した後続処理用データ。

#### 人工流量の生成（原本から再作成する場合のみ）

配布用サンプルを原本から準備し直す場合に限り、原本の利用権限を確認して次を実行します。通常の利用者に必須の工程ではありません。

```bash
bash observation/s00-GRDC_dummy_generate.sh
```

原本の`raw_day/`は変更せず、1990年の人工流量を`dummy_raw/`へ生成します。流量は欠測日を除いて10日単位で一定とし、元の欠測を埋めません。生成条件による追加欠測もあり、詳細は[Observation README](observation/README.md)を参照してください。加工しても再配布が自動的に許可されるわけではありません。

生成済みの`dummy_raw/`、または対応する`processed/`が提供されていれば、原本へのアクセスなしでチュートリアルを進められます。`processed/`を利用する場合はs00とs12を省略できます。未提供の場合は、利用条件を確認したサンプルを入手してください。

#### 地点一覧の作成

元カタログから地点一覧を作る処理を確認します。

```bash
bash observation/s11-GRDC_dummy_station_list.sh
```

`observation/sample_discharge/GRDC_dummy/`に`Station_List.csv`と`Station_List_metadata.json`を出力します。入力カタログ・一覧は同梱済みなので、この処理は省略できます。

**s11を実行してもs12の入力は自動では切り替わりません。** サンプルではs12の既定の`stations_selected.csv`（100地点）を維持してください。s11の全地点一覧へ切り替えると、サンプルの対象地点が変わります。

#### 観測の変換

`dummy_raw/`の人工流量を、後続処理が読む共通形式へ変換します。s12はs00の生成サマリーとハッシュを確認し、元の`raw_day/`を直接読むことはありません。

```bash
bash observation/s12-GRDC_dummy_convert.sh
```

主な出力は次の3ファイルです。

```text
observation/sample_discharge/GRDC_dummy/processed/
├── discharge.nc
├── stations.csv
└── metadata.yaml
```

後続処理はこの`stations.csv`を観測地点情報の基準として使います。対応する人工データの3ファイルが提供されていれば、s12も省略できます。NetCDFの`data_origin="artificial_test"`と生成サマリーの情報を確認し、旧実観測の結果と混在させないでください。

#### 観測の診断図

地点分布・観測の利用可能性・平均流量を地図で確認します。

```bash
bash observation/s13-GRDC_dummy_show_map.sh
```

出力は同じ製品内の`figures/grdc_station_maps_1990_1990.png`と`grdc_station_maps_1990_1990_statistics.csv`です。人工データの1990年を診断します。対応する保存済み図を確認する場合は再描画を省略できます。

背景はCartopy／Natural Earthで、CaMa-Flood地図は使いません。初回に地理データをダウンロードしてキャッシュする場合があります。

![GRDC_dummyの観測診断図](observation/sample_discharge/GRDC_dummy/figures/grdc_station_maps_1990_1990.png)

*図2.1　1990年の人工流量の診断例。左上から利用可能年数、最初の有効年、最後の有効年、平均流量。赤い×は診断値が未定義の地点です。*

詳細は[Observation README](observation/README.md)を参照してください。

### 2.2 地図データの準備（Map）

モデル用と可視化用の地図を分けて使用します。どちらもサンプルに同梱済みです。

| 地図 | 既定の場所 | 用途 |
| --- | --- | --- |
| モデル用（`MODEL_MAP_DIR`） | `map/cama-flood/glb_15min/` | Matchupの格子定義・観測地点の割当 |
| 可視化用（`VIS_MAP_DIR`） | `map/visualization/cama_glb_15min/` | Metrics・Analysisの背景地図 |

可視化用サブ流域を作成する手順を確認する場合は、次を実行します。

```bash
bash map/s11-subbasin_map.sh
```

主な出力は可視化用地図内の`subbasin.bin`と、`figure/subbasin_outlet_area.png`・`figure/subbasin_ids.png`です。背景に必要なサブ流域は同梱済みなので、再作成は省略できます。実行する場合は既存の`subbasin.bin`などを上書きする設定に注意してください。

CaMa-Floodの観測地点・格子割当表は、外部のAllocRiverGaugeなどで作成します。この手順では同梱の`map/cama-flood/glb_15min/GRDC_alloc.txt`を利用し、新しい割当表は作成しません。

詳細は[Map README](map/README.md)を参照してください。

### 2.3 モデル出力の準備（Models）

全手順を実行する場合は、GitHubに含まれない1年分のGrADSモデル出力を取得します。

- [サンプルデータ配布（Dropbox）](https://www.dropbox.com/scl/fo/0ddm1b3sn9wi9z9a1zrsm/ABmsnldd8sUTNDWE7Ozb5Gk?rlkey=zxztlqrws3iiz8bpxnnx5d33c&st=kbya116z&dl=0)
- パスワード：`bench_v2`

展開後、3つの実験ディレクトリを次の場所へ配置します。

```text
models/sample_cmf_v430_bin/
├── glb_15min_full/
│   ├── outflw1990.bin
│   └── sfcelv1990.bin
├── glb_15min_kine/       # 同じファイル名
└── glb_15min_nofld/      # 同じファイル名
```

ダウンロード後は対象年と配置を確認してください。**同梱Matchupを使う場合は、ダウンロードと本節の処理をまとめて省略できます。**

#### CTLの準備

バイナリの読み方を記述するGrADS CTLを作成します。

```bash
bash models/s01-generate_ctl.sh
```

各実験に`outflw.ctl`・`sfcelv.ctl`を出力します。対象は既定で1990年です。対応するCTLは同梱済みなので、既存の記述を利用する場合は再作成を省略できます。

#### NetCDFへの変換

続いて、既定のMatchupが読む年別NetCDFへ変換します。

```bash
bash models/s02-convert_grads_to_netcdf.sh
```

入力は`models/sample_cmf_v430_bin/`、出力は`models/sample_cmf_v430/<実験名>/o_outflw1990.nc`・`o_sfcelv1990.nc`です。3実験の完了とファイルを確認します。これらの格子NetCDFもGitHubには含まれません。既に変換済みの場合、またはMatchupでGrADSを直接読む場合は省略できます。

#### Matchupに合わせる設定

通常は上の順にNetCDFへ変換し、Matchupの既定設定をそのまま使います。GrADSを直接読む場合だけ、`matchup/s11-GRDC_dummy_extract.sh`冒頭を下表に合わせて変更します。

| Matchupの設定 | NetCDFを使う既定の手順 | GrADSから直接抽出する場合 |
| --- | --- | --- |
| `MODEL_FORMAT` | `"netcdf"` | `"grads"` |
| `DATASET` | `"sample_cmf_v430"` | `"sample_cmf_v430"`のまま |
| `MODEL_OUTPUT_ROOT` | `""`（`models/sample_cmf_v430`を参照） | `"models/sample_cmf_v430_bin"`を明示 |
| `YEARS` | `(1990)` | `(1990)` |

GrADSでは`CTL_FILE="outflw.ctl"`・`TIME_CONVENTION="cama-end"`を維持します。入力元だけを指定し、`DATASET`とMatchup出力先は変えないため、以後のMetrics・Analysisの既定パスも使えます。NetCDFも既定の`cama-end`で変換し、時刻を手で追加補正しないでください。

形式・時刻規約の詳細は[Models README](models/README.md)を参照してください。

### 2.4 モデル流量の地点抽出（Matchup）

標準化済み地点情報と同梱の格子割当表を使い、モデルから観測地点の流量を抽出します。2.3で選んだ入力形式・場所を確認して実行します。

```bash
bash matchup/s11-GRDC_dummy_extract.sh
```

主な出力は3実験それぞれの次の2ファイルです。

```text
matchup/sample_cmf_v430/<実験名>/
├── GRDC_dummy_discharge.nc
└── GRDC_dummy_station_summary.csv
```

**この3実験分のMatchup出力はGitHubに同梱されています。** 利用する場合はモデル出力のダウンロード・2.3・本節の実行を省略して、2.5へ進めます。全体を学ぶ場合は、モデル準備に続いてMatchupも実行することを推奨します。

実行後は3実験の完了メッセージとサマリーの`matchup_status`を確認してください。`extracted`でも観測との有効な比較日があるとは限りません。日付対応と評価はMetricsで行います。詳細は[Matchup README](matchup/README.md)を参照してください。

### 2.5 Metrics：日流量の精度評価

本節の図とスコアは人工観測`GRDC_dummy`を使った出力例です。処理の動作と出力形式の確認に用い、科学的なモデル性能の判断には使わないでください。モデル流量自体は加工していません。

同梱または再作成した観測・Matchupを使い、次の4処理を順に実行します。既定の評価期間は1990年、基準はKINE、比較はFULL・NOFLDです。入力を変更した場合は各スクリプトの製品名・実験名・評価期間もそろえてください。

#### 地点別指標の計算

```bash
bash metrics/s11-GRDC_dummy_daily.sh
```

観測とモデル流量を地点ID・日付で対応させ、NSE・KGE・Bias・RMSEなどを計算します。各実験の`metrics/sample_cmf_v430/<実験名>/`に`GRDC_dummy_daily_metrics.csv`・`.nc`を出力します。

#### Improvement Indexの計算

```bash
bash metrics/s12-GRDC_dummy_improvement.sh
```

保存済み指標から、KINEを基準にFULL・NOFLDのIMIを計算します。出力は`metrics/sample_cmf_v430/comparison/GRDC_dummy_daily/`の`glb_15min_full_vs_glb_15min_kine.csv`・`.nc`と、同様の`glb_15min_nofld_vs_glb_15min_kine.csv`・`.nc`です。

IMIは正が改善、負が悪化です。未定義の場合はNaNで、生のBias・RMSEのIMIは未対応です。異なる実験の有効比較日数も確認してください。

#### ハイドログラフ

```bash
bash metrics/s13-GRDC_dummy_hydrograph.sh
```

観測・モデルの時系列と保存済み評価値を地点ごとに表示します。`metrics/sample_cmf_v430/hydrograph/detail/`・`overview/`へ面積クラス別PDFを出力し、同じ`hydrograph/`内の`*_hydrograph_pdf_index.csv`に正確なPDF名を記録します。

![1990年の6地点のハイドログラフ例](docs/figures/metrics_dummy_hydrograph.png)

*図2.5-1　1990年の6地点の流量比較。観測線は人工流量`GRDC_dummy`、青はKINE、赤はFULL、緑はNOFLDです。ダミー観測流量の階段状変化は10日単位で一定値にする意図的な加工であり、実際の日流量変動を表しません。図中のB・C1・C2はそれぞれの実験の略記です。*

#### 性能の地理分布図

```bash
bash metrics/s14-GRDC_dummy_map.sh
```

保存済み指標・IMIと2.2の可視化用地図から、`metrics/sample_cmf_v430/figure/GRDC_dummy_daily_global_metrics.pdf`と同名の`.json`を作成します。指標やIMIは再計算しません。

![KGEとKINEに対するIMIの地理分布例](docs/figures/metrics_dummy_kge_map.png)

*図2.5-2　1990年のKGEとKINEに対するIMI。KGEは大きいほど良好で、IMIは青が改善、赤が悪化を示します。各パネルの表示地点数と凡例も確認してください。*

計算結果を作り直す場合はs11→s12、可視化する場合はその後にs13・s14を実行します。対応する保存済み結果・PDFを利用する処理は省略できます。CSVの期間・`n_valid_pairs`・`status`、PDFの実験名・地点数・欠測表示を確認してください。全地点で評価できたとは限りません。詳細は[Metrics README](metrics/README.md)を参照してください。

### 2.6 Analysis：ベンチマーク結果の集計と比較

以下のスコア表・CDF・流域面積別診断図も、人工観測`GRDC_dummy`による動作確認・出力形式の例です。数値や順位から実際のモデル性能を評価することはできません。

#### 非加重分析

```bash
bash analysis/s11-GRDC_dummy_unweighted.sh
```

観測の利用可能性で地点を選択し、各地点を等しく扱った性能表・CDF・散布図・面積別診断図を作成します。非加重性能表は地点別値の**中央値**です。既定は観測欠測率20%以下で選択し、`MIN_VALID_YEARS=2.0`は別モード用のため、1年サンプルには適用しません。

出力先は`analysis/sample_cmf_v430/GRDC_dummy_daily/`です。`station_selection.csv`・`station_selection_summary.json`に選択を保存し、`score_table_summary_unweighted.csv`と`figure/score_table_performance_summary_unweighted.pdf`、`figure/metrics_cdf_unweighted.pdf`などを出力します。

![非加重の性能集計例](docs/figures/analysis_dummy_unweighted.png)

*図2.6-1　非加重の地点中央値。左は各実験の性能、右はKINEを基準にした比較。各セルの`n`も確認します。*

#### 面積クラスの寄与をそろえる加重分析

```bash
bash analysis/s12-GRDC_dummy_weighted.sh
```

**結果を再作成する場合は、非加重s11の後に実行してください。** s11の保存済み地点選択を引き継ぎます。`WEIGHT_MODE="area_class_balanced"`は流域面積クラスごとの寄与をそろえ、地点数の多いクラスだけが集計を支配することを抑えます。面積そのものに比例した重みではありません。

既定の`WEIGHT_AGGREGATION="both"`では加重平均と加重中央値の両方を計算・保存します。スコア表は`score_table_area_class_balanced_mean.csv`・`score_table_area_class_balanced_median.csv`と対応する`figure/`内のPDFに出力されます。ここでは加重中央値の表を示します。CDFは`figure/metrics_cdf_area_class_balanced.pdf`、重みの診断は`area_class_weights.csv`・`area_class_weight_summary.csv`に保存します。

![面積クラスをそろえた性能分布例](docs/figures/analysis_dummy_weighted_cdf.png)

*図2.6-2　加重CDF。縦軸は累積重みで、面積クラスの寄与をそろえた性能分布を示します。*

![面積クラスの寄与をそろえた加重中央値スコア表](docs/figures/analysis_dummy_weighted_median.png)

*図2.6-3　1年サンプルによる加重中央値スコア表の出力例。*

両分析とも、対応する保存済み結果・図を確認する場合は再実行を省略できます。再作成した場合は選択表の件数、各スコア表の`n_stations`、重み診断と全工程の完了を確認します。面積不明や指標欠測により、加重・非加重の集計地点数は一致しない場合があります。

#### 流域面積別の性能比較

非加重s11が出力する`figure/metrics_by_area.pdf`では、流域面積クラスごとに各実験の性能と保存済みIMIを比較できます。この図は各クラス内の地点を等しく扱う診断で、面積クラスの寄与をそろえた加重集計とは別です。

![流域面積クラス別の性能とIMIのボックスプロット](docs/figures/analysis_dummy_area_boxplots.png)

*図2.6-4　流域面積別の性能分布。各指標の左側は元指標（誤差指標は図示の絶対値）、右側はKINEに対するIMIです。箱は25–75%点、箱内の線は中央値を示します。クラス別の地点数と、表示範囲外の値があることにも注意してください。*

#### 結果の見方

まずKINE・FULL・NOFLDの元指標を比較します。NSE・KGEは大きいほど、誤差は0に近いほど良好です。CDFでは性能の分布と裾を見ます。重み付けは集計への寄与を変えるもので、モデル流量や地点別の精度を改善する処理ではありません。

スコア表のC2とMetricsで保存したIMIは別規約です。比較欄は図の注記・凡例に従い、符号を一律に解釈しないでください。非加重と加重で集計結果が変わることも、出力例で確認します。

詳細は[Analysis README](analysis/README.md)を参照してください。これで1年サンプルの一連の処理は終了です。


<a id="section-3"></a>

## 第3章　長期間テスト：約30年の評価

### 3.0 実データを用いた長期間ベンチマークの概要

本章では、CaMa-Floodの計算流量を実際のGRDC観測と比較し、河川流下と氾濫原の表現が日流量の再現性に与える影響を調べます。ソフトウェアの実行確認を主目的とする第2章から、実データを用いた性能評価へ進みます。

現在の例は、同じ`glb_15min`格子の次の3実験を比較します。

- `glb_15min_kine`：Kinematic-waveによる実験。比較の基準（KINE）。
- `glb_15min_full`：局所慣性流の力学を用いる構成（FULL）。完全な二次元浅水流モデルという意味ではありません。
- `glb_15min_nofld`：氾濫原貯留を除いた構成（NOFLD）。KINEとの比較で氾濫原貯留の影響を調べます。

既定の評価期間は**1990年1月1日〜2020年12月31日（両端を含む31年間）**です。長期間を対象とすることで、1年サンプルより幅広い年々変動・流況に基づいて性能を検討できます。ただし、観測の空間分布や有効期間の偏りは残ります。期間の長さだけで結果の頑健性や特定構成の優位性を保証するものではありません。

| 第2章：サンプル | 第3章：実データによる長期間評価 |
| --- | --- |
| 1990年の1年間 | 1990–2020年の31年間 |
| 人工観測`GRDC_dummy`を使用 | 利用者が実観測`GRDC_2019`を取得・準備 |
| 計算済みMatchupを同梱 | モデル出力を準備し、Matchupを実行 |
| `s*.sh`を使用 | `t*.sh`を使用 |
| 各スクリプトの`USER SETTINGS`を編集 | `settings/`の共通設定と処理固有の設定を使用 |

本章では、GRDC観測とCaMa-Floodのモデル出力を比較します。本番用GRDC観測はライセンス・再配布制限のため同梱されないので、利用者がGRDCの公式窓口から別途取得し、利用条件に従って管理してください。第2章のサンプルがあることは、本番観測がそろっていることを意味しません。

長期間評価用のCaMa-Flood NetCDFデータセット`test_cmf_v430`はDropboxで別途配布されています。GitHubには含まれません。取得先とパスワードは3.4を参照してください。第2章の1年分サンプルとは別のデータセットです。

開始前に、対象地点のGRDC日流量・地点一覧、3実験の年別NetCDF出力、シミュレーション格子に合うモデル用地図・格子割当表を準備します。準備した観測と抽出済みモデル流量を、同じ期間・実験設定で評価します。

### 3.1 テスト実験の共通設定（settings/）

処理はObservation → Models → Matchup → Metrics → Analysisと進みます。各段階で観測製品・モデル実験・期間・入出力先が食い違わないよう、本番用`t*.sh`は共通の設定を読み込みます。設定しただけで全工程が一括実行されるわけではありません。

#### 3.1.1 設定ファイルの役割

最初に確認するのは、実験の設定をまとめた**`settings/test_cmf-GRDC.sh`**です。現在の内部プロファイル名は`test_cmf-GRDC`で、観測製品名`GRDC_2019`とは区別します。

| ファイル | 利用者が確認する内容 |
| --- | --- |
| `settings/common.sh` | Python、モデル形式、モデル用・可視化用地図、時刻規約、上書き、並列数などの共通既定値 |
| `settings/test_cmf-GRDC.sh` | データセット、観測製品、基準・比較実験、評価期間、モデルレコード期間、観測入力の名前・場所 |
| `settings/load.sh` | 設定の読込み・検証とパスの組立て。通常は編集しない |

本番処理の並列数は`settings/common.sh`の`MAX_PARALLEL_JOBS`（標準値4）が
全体の上限です。`BENCHMARK_MAX_PARALLEL_JOBS`で実行時に変更できます。
年・実験・描画ジョブの数や各段階の上限がそれより小さい場合は、その数まで
自動的に絞られます。逐次処理の段階は並列化されません。

実験を変更するときはプロファイルを編集し、共通の動作を変更する場合だけ`common.sh`も確認します。旧プロファイル名の互換エイリアスはありませんが、`t11-GRDC_2019_extract.sh`など既存の実行スクリプト名は変わりません。

#### 3.1.2 現在の実験設定

現行プロファイルの主要部分は次のとおりです。

```bash
DATASET="test_cmf_v430"
OBS_PRODUCT="GRDC_2019"

MODEL_MAP="glb_15min"
MODEL_FORMAT="netcdf"

BASELINE="glb_15min_kine"
COMPARISONS=("glb_15min_full" "glb_15min_nofld")

EVAL_START_DATE="1990-01-01"
EVAL_END_DATE="2020-12-31"

MODEL_RECORD_START_DATE="1990-01-01"
MODEL_RECORD_END_DATE="2020-12-31"
```

`DATASET`はモデルと処理結果をまとめる識別名で、絶対パスではありません。既定ではNetCDF形式のモデルを`models/test_cmf_v430/`から読み、`matchup/test_cmf_v430/`・`metrics/test_cmf_v430/`・`analysis/test_cmf_v430/`にも同じ識別名の出力先を使います。外部ディスクを使う場合は、識別名ではなく対応するパス設定を変更します。

`OBS_PRODUCT`は観測製品を識別します。現在は`OBSERVATION_ROOT="observation/discharge"`と組み合わせて`observation/discharge/GRDC_2019/`を参照します。プロファイルには元観測のサブディレクトリや地点一覧名もあるので、取得したファイルの配置と合わせてください。

`MODEL_MAP`は地点抽出に使うモデル格子で、シミュレーションの格子と一致させます。図の背景は独立した`VIS_MAP`で、既定値は`common.sh`の`cama_glb_15min`です。モデル用地図と可視化用地図を入れ替えないでください。

`BASELINE`は科学的な比較の基準、`COMPARISONS`は基準に対して評価する実験です。実験ディレクトリ名と一致させ、評価の途中で基準を意図せず変えないようにします。

**`EVAL_*`と`MODEL_RECORD_*`は別の設定です。** 前者は評価する物理的な日流量の日付、後者は元モデル出力のレコードラベルです。区間末時刻を用いる入力では日付の意味が異なるため、現在の値が同じでも、どちらかを変更すると他方も自動で切り替わるとは考えないでください。

#### 3.1.3 本番スクリプトへの適用

通常は次の順に準備します。

1. `settings/test_cmf-GRDC.sh`で実験を設定する。
2. `settings/common.sh`の形式・時刻規約・実行環境などを確認する。
3. 設定に対応する入力ファイルを準備する。
4. 本番用`t*.sh`を処理順に実行する。

例えば、観測・モデルの準備を終えた後の次のコマンドは、設定を自動で読み込みます。別途`source`してから実行する必要はありません。

```bash
bash matchup/t11-GRDC_2019_extract.sh
bash metrics/t11-GRDC_2019_daily.sh
```

標準の`MODEL_FORMAT="netcdf"`では、Matchupは年別NetCDFを直接読みます。CTL生成・バイナリ変換は必要ありません。GrADSバイナリを使う場合は、任意の代替入力として`MODEL_FORMAT="grads"`を選びます。

設定の優先順位は、低い方から次のとおりです。

`common.sh → test_cmf-GRDC.sh → LOCAL OVERRIDES → BENCHMARK_*`

各スクリプト固有の表示・出力オプションなどは、引き続き`LOCAL OVERRIDES`にあります。同じ項目を後の段階で指定すると、前の値を上書きします。

一時的にFULLだけを抽出する場合は、プロファイルを編集せずに次のように指定できます。

```bash
BENCHMARK_RUN_EXPERIMENTS="glb_15min_full" \
bash matchup/t11-GRDC_2019_extract.sh
```

この指定は今回の処理対象を絞るもので、科学的な基準実験KINEをFULLへ変える操作ではありません。

#### 3.1.4 新しいテストを準備するとき

観測製品 → モデルデータセット → 基準・比較実験 → 評価期間の順に決め、最後にモデル形式・モデル格子・入力ディレクトリを確認します。標準の共通既定値は`MODEL_FORMAT="netcdf"`、`TIME_CONVENTION="cama-end"`です。NetCDFでは保存された時刻をそのまま使います。GrADSバイナリを選ぶ場合のみ、対応するCTLと`CTL_FILE`を用意します。

標準化済み観測の`discharge.nc`・`stations.csv`、各実験のモデル出力、対応するモデル用地図・割当表が、設定した場所にあることを確認します。実行時に表示される実験名・期間・解決済みパスも確認してください。スクリプト内や実行時の指定が共通値を上書きしている場合があります。

設定変更は、以前保存した観測・Matchup・Metrics・Analysisを自動で作り直しません。影響する処理を順に再実行し、前の条件の結果を混ぜないようにします。既定の`OVERWRITE=true`で結果を置き換えたくない場合は、実行前に保存先や上書き設定を見直してください。

設定の詳細、利用可能なパス指定、一時的な上書きと記録の仕様は[設定ガイド](settings/README.md)を参照してください。本節では共通設定までを扱い、各データの準備・実行手順は続く節で説明します。


### 3.2 GRDC観測データの準備

本節では取得済みの実GRDC日流量を、後続処理が読む共通形式へ変換します。3本の本番用`t*.sh`は3.1の共通設定を自動で読み込みます。以下のコマンドは、Python環境を有効にしてリポジトリのトップディレクトリから実行してください。

#### 3.2.1 必要な観測データ

本番用GRDC観測は、利用・再配布制限のためBenchmark_v2には同梱しません。GRDCの公式窓口から利用者が取得し、適用される条件に従って管理してください。必要なのは日流量ファイルと処理対象の地点一覧です。適切な一覧がない場合は、一覧を作成するためのGRDC/MERIT地点カタログも準備します。

`settings/test_cmf-GRDC.sh`の既定値に対応する入力配置は次のとおりです。

```text
observation/discharge/GRDC_2019/
├── GRDC_Day/
│   └── <station_id>_Q_Day.Cmd.txt   # 取得した各地点の日流量
├── Station_List.csv               # 既存の適切な一覧、またはt11で作成
└── GRDC_MERIT_v400.xlsx           # t11を実行する場合の元カタログ
```

製品名は`OBS_PRODUCT="GRDC_2019"`、その親は`OBSERVATION_ROOT="observation/discharge"`です。`OBS_RAW_SUBDIR="GRDC_Day"`、`OBS_CATALOGUE_NAME="GRDC_MERIT_v400.xlsx"`、`STATION_LIST_NAME="Station_List.csv"`を取得ファイルの配置・名前と合わせます。`PRODUCT_VERSION="2019"`は変換時に記録する製品版で、評価期間を指定する値ではありません。

元カタログ・入力地点一覧は、変換後の`processed/stations.csv`とは別のファイルです。入力の詳しい要件は[Observation README](observation/README.md)を参照してください。

#### 3.2.2 地点一覧の準備

GRDC/MERIT地点カタログから処理対象の一覧を作成する場合に実行します。

```bash
bash observation/t11-GRDC_2019_station_list.sh
```

既定では上記のExcelカタログから、同じ製品ディレクトリに`Station_List.csv`と`Station_List_metadata.json`を出力します。すでに適切な地点一覧があれば、この処理は省略できます。

**本番の既定設定では、この`Station_List.csv`をt12がそのまま読みます。** t11の出力先だけを独自に変更した場合は自動では追従しないため、t12側の`STATION_LIST_NAME`または`STATION_LIST`も合わせてください。完了メッセージの出力先と、意図した対象地点の一覧になっていることを確認します。

#### 3.2.3 GRDC観測の変換

日流量ファイルと地点一覧を準備したら実行します。元のGRDCファイルから始める場合は、この変換が必要です。

```bash
bash observation/t12-GRDC_2019_convert.sh
```

既定の入力は`GRDC_Day/`と`Station_List.csv`、出力は次の3ファイルです。

```text
observation/discharge/GRDC_2019/processed/
├── discharge.nc
├── stations.csv
└── metadata.yaml
```

変換では元データの全期間を保持し、共通設定の評価期間だけに切り詰めません。ログの要求・読込み・原ファイル不足の地点数と3ファイルの出力を確認してください。既定は上書きが有効なので、既存成果物を保持する場合は実行前に設定を確認します。

後続のMatchupは標準化済み`stations.csv`を地点情報に使い、Metrics・Analysisは処理に応じて観測流量や地点情報を読みます。観測の変換自体はモデル流量の抽出や性能評価を行いません。同じ入力・条件で作成済みの標準化観測があれば、再変換は省略できます。

#### 3.2.4 観測の可視化と確認

```bash
bash observation/t13-GRDC_2019_show_map.sh
```

`processed/`の観測流量・地点情報から、利用可能な観測年数、最初と最後の有効観測年、平均観測流量の4枚の地図を作成します。背景はCartopy／Natural Earthを使用し、モデル用地図は不要です。

既定の出力は`observation/discharge/GRDC_2019/figures/grdc_station_maps_1970_2020.png`と、同じ場所の`grdc_station_maps_1970_2020_statistics.csv`です。描画期間はt13の`START_YEAR=1970`・`END_YEAR=2020`で指定し、共通の評価期間とは独立しています。

次の処理へ進む前に、地点分布、観測の利用可能性、欠測を示す印を図と統計CSVで確認してください。可視化は確認のために推奨します。同じ条件の保存済み図を確認する場合は、再描画を省略できます。

![GRDC_2019の観測診断図](docs/figures/observation_test_station_maps.png)

*図3.1　実観測`GRDC_2019`の地点分布・利用可能性・平均流量。本番Observationの診断図で、表示対象は1970〜2020年です（ベンチマーク評価期間の1990〜2020年とは異なります）。*


### 3.3 地図データの準備

モデル用地図と可視化用地図の違いは2.2を参照してください。

#### 同じCaMa-Flood地図を使う場合

サンプルと同じCaMa-Flood地図`glb_15min`を使う場合、付属の地図データと地点割当表を再利用できます。ただし、割当表に対象観測地点が含まれていることを確認してください。

#### 解像度や河川網を変更する場合

解像度や河川網を変更する場合は、対応するCaMa-Floodモデル用地図を準備します。Matchupでは、観測地点とモデルの河川格子を対応付ける割当表も必要です。

#### GRDC観測地点の格子割当

CaMa-Floodでは、GRDC観測地点を河川網に割り当てる**AllocRiverGauge**を利用できます。出力は通常`GRDC_alloc.txt`です。対象モデル用地図のディレクトリに配置するか、`ALLOCATION_TABLE`でファイルを指定してください。

新たに作成した割当表を使う前に、Matchupが読み取れる形式であることを確認してください。割当内容は、対象観測地点と実際に使うモデル格子に整合している必要があります。

割当手順は[AllocRiverGaugeマニュアル](legacy/AllocRiverGauge/doc/Manual.md)、地図データの要件は[Map README](map/README.md)を参照してください。

### 3.4 CaMa-Floodモデル出力の準備

CaMa-Floodのシミュレーション出力は、原則として利用者が準備します。第3章のベンチマーク用データセット`test_cmf_v430`は、NetCDF形式でDropboxから別途ダウンロードできます（GitHubには含まれません）。

- ダウンロード：[test_cmf_v430（Dropbox）](https://www.dropbox.com/scl/fo/0ddm1b3sn9wi9z9a1zrsm/ABmsnldd8sUTNDWE7Ozb5Gk?rlkey=zxztlqrws3iiz8bpxnnx5d33c&st=r962zo9c&dl=0)
- パスワード：`bench_v2`

このベンチマークの設定は、`DATASET="test_cmf_v430"`、`MODEL_FORMAT="netcdf"`、`MODEL_MAP="glb_15min"`、`OBS_PRODUCT="GRDC_2019"`です。比較する実験は、基準の`glb_15min_kine`、および`glb_15min_full`と`glb_15min_nofld`です。

ダウンロードした年別ファイルを、次のように`models/test_cmf_v430/`へ配置します。Matchupは各実験の`o_outflwYYYY.nc`を読み込みます。

```text
models/test_cmf_v430/
├── glb_15min_kine/
│   ├── o_outflw1990.nc
│   └── ...
├── glb_15min_full/
│   ├── o_outflw1990.nc
│   └── ...
└── glb_15min_nofld/
    ├── o_outflw1990.nc
    └── ...
```

独自のシミュレーションを使う場合も、Matchupが読み込める形式・ファイル名・配置を用意するか、関連設定を調整してください。NetCDF配布データではCTL作成とGrADSからの変換は不要です。観測データなど他の入力準備ができたら、Matchupへ進みます。

GrADSバイナリから始める場合に限り、次の処理を利用できます。**ダウンロードしたNetCDFデータには実行しないでください。**

```bash
bash models/t01-generate_ctl.sh
bash models/t02-convert_grads_to_netcdf.sh
```

変換手順は[Models README](models/README.md)を参照してください。


### 3.5 Matchup：観測地点でのモデル流量抽出

Observation、地図、モデル出力の準備ができたら、Matchupを実行します。準備済みの地点割当表を使い、GRDC観測地点に対応するモデル河川流量を抽出します。

```bash
bash matchup/t11-GRDC_2019_extract.sh
```

設定は`settings/test_cmf-GRDC.sh`から自動で読み込まれます。標準設定では`models/test_cmf_v430/`の年別NetCDFを読み込み、KINE（`glb_15min_kine`）、FULL（`glb_15min_full`）、NOFLD（`glb_15min_nofld`）の各実験を処理します。Section 3.1–3.4の準備が整っていれば、通常は追加設定不要です。

地点別の抽出結果は`matchup/test_cmf_v430/<EXPERIMENT>/`に保存されます。主な出力は`GRDC_2019_discharge.nc`と`GRDC_2019_station_summary.csv`です。

Matchupが行うのは空間的な流量抽出です。観測流量との比較・評価は、次のMetricsで行います。

### 3.6 Metrics：流量再現精度の評価

Metricsでは、GRDC観測とMatchupで作成した地点別モデル流量を使って精度を評価します。`settings/test_cmf-GRDC.sh`の設定は各スクリプトで自動的に読み込まれます。次の順に実行してください。

```bash
bash metrics/t11-GRDC_2019_daily.sh
bash metrics/t12-GRDC_2019_improvement.sh
bash metrics/t13-GRDC_2019_hydrograph.sh
bash metrics/t14-GRDC_2019_map.sh
```

| スクリプト | 内容 |
| --- | --- |
| `t11-GRDC_2019_daily.sh` | 日流量を地点・日付で対応させ、NSE、KGE、相関、Biasなどの地点別指標を計算します。 |
| `t12-GRDC_2019_improvement.sh` | KINEを基準に、FULL・NOFLDのImprovement Index（IMI）を計算します。 |
| `t13-GRDC_2019_hydrograph.sh` | 観測・計算流量の概要期間と詳細期間のハイドログラフPDFを作成します。 |
| `t14-GRDC_2019_map.sh` | 保存済み指標とIMIの空間分布を全球マップにします。 |

t11・t12が評価結果を計算し、t13・t14は保存済みの結果を可視化します。主な出力先は`metrics/test_cmf_v430/`です。

- t11：各実験ディレクトリに`GRDC_2019_daily_metrics.csv`と`GRDC_2019_daily_metrics.nc`を保存します。
- t12：`comparison/GRDC_2019_daily/`に、FULL・NOFLDそれぞれの`<EXPERIMENT>_vs_glb_15min_kine.csv`と`.nc`を保存します。
- t13：`hydrograph/detail/`と`hydrograph/overview/`にPDFを保存します。既定の面積階級分割では`GRDC_2019_hydrograph_lt1000km2.pdf`、`..._1000-10000km2.pdf`、`..._10000-100000km2.pdf`、`..._ge100000km2.pdf`、`..._unknown.pdf`などになり、overviewには`_overview`が付きます。1階級を複数PDFに分ける場合は範囲名の後に`_part01`などが付きます。PDF一覧`GRDC_2019_hydrograph_pdf_index.csv`と期間選択`GRDC_2019_hydrograph_period_selection.csv`も`hydrograph/`直下に出力されます。
- t14：`figure/GRDC_2019_daily_global_metrics.pdf`と、その設定・ページ情報を含む`.json`を保存します。

ハイドログラフの既定名は`GRDC_2019_hydrograph.pdf`を基準にし、面積階級・overview・分割番号を付加します。以下は実観測`GRDC_2019`を使った`test_cmf_v430`の本番結果です。指標の評価期間は1990〜2020年で、詳細ハイドログラフの表示期間は地点ごとに異なります。

![GRDC_2019本番ベンチマークのハイドログラフ](docs/figures/metrics_test_hydrograph.png)

*図3.2　実観測とKINE・FULL・NOFLDの流量。左上から行順に、ROCKY REACH DAM（4115204、2017–2018年）、LABREA（3625340、2008–2009年）、UBILEYNAYA（2998110、2006–2007年）、PICHI MAHUIDA（3275750、2012–2013年）、FORT VERMILION（4208452、2016–2017年）、BELOW WELLS DAM（4115205、2017–2018年）。指標は1990〜2020年の有効な比較日に基づきます。*

![GRDC_2019本番ベンチマークのKGE・IMI全球分布](docs/figures/metrics_test_kge_map.png)

*図3.3　実観測`GRDC_2019`による1990〜2020年のKGEと、KINEを基準としたFULL・NOFLDのIMI。各パネルは共通の有効3,381地点を表示します。KGEは大きいほど良好で、IMIは青が改善、赤が悪化、白が変化なしを示します。*

指標の詳細とサンプルでの実行手順は[第2章](#section-2)および[Metrics README](metrics/README.md)を参照してください。

### 3.7 Analysis：ベンチマーク結果の集計と比較

Analysisは地点別の評価結果を集約し、CaMa-Floodの実験間で比較します。まず非加重分析で地点選択を保存し、その後に面積クラス間の寄与をそろえた分析を実行します。両スクリプトは`settings/test_cmf-GRDC.sh`の共通設定を自動で読み込みます。

```bash
bash analysis/t11-GRDC_2019_unweighted.sh
bash analysis/t12-GRDC_2019_weighted.sh
```

| スクリプト | 内容 |
| --- | --- |
| `t11-GRDC_2019_unweighted.sh` | 観測の利用可能性に基づき地点を選び、非加重中央値の性能スコア表、CDF、散布図、流域面積別の診断図を作成します。 |
| `t12-GRDC_2019_weighted.sh` | t11で保存した地点選択を使い、面積クラス間の寄与をそろえた性能集計とCDFを作成します。加重中央値のスコア表を確認します。 |

出力先は`analysis/test_cmf_v430/GRDC_2019_daily/`です。主な出力は`t11`の`station_selection.csv`、`score_table_summary_unweighted.csv`、`figure/score_table_performance_summary_unweighted.pdf`と、`t12`の`score_table_area_class_balanced_median.csv`、`figure/score_table_area_class_balanced_median.pdf`、`figure/metrics_cdf_area_class_balanced.pdf`です。加重平均も設定既定値に従って計算・保存されます。

以下は実観測`GRDC_2019`を使った`test_cmf_v430`の1990〜2020年の本番結果です。観測の利用可能性に基づく選択は1,452地点で、各指標の有効地点数は図中に示します。

![GRDC_2019本番ベンチマークの非加重スコア表](docs/figures/analysis_test_unweighted.png)

*図3.4　非加重の地点中央値スコア表。各実験の絶対スコアとKINE基準のC1・C2・C3を示します。*

![GRDC_2019本番ベンチマークの面積クラス加重CDF](docs/figures/analysis_test_weighted_cdf.png)

*図3.5　流域面積クラス間の寄与をそろえた加重CDF。縦軸は累積重みです。*

![GRDC_2019本番ベンチマークの加重中央値スコア表](docs/figures/analysis_test_weighted_median.png)

*図3.6　流域面積クラス間の寄与をそろえた加重中央値スコア表。加重平均も別の成果物として保存されます。*

![GRDC_2019本番ベンチマークの流域面積別診断図](docs/figures/analysis_test_area_boxplots.png)

*図3.7　流域面積クラス別の指標とKINEに対するIMIの分布。クラス内の各地点を等しく扱った診断です。*

詳細は[Analysis README](analysis/README.md)を参照してください。

<a id="section-4"></a>

## 第4章　開発メモと今後の展望

### 4.1 独自データ・実験設定の追加

既存のデータ形式と処理方法を使う場合は、設定プロファイルと本番スクリプトを
追加して、独自のデータセットやモデル実験を実行できます。

1. `settings/test_cmf-GRDC.sh`をコピーし、新しい名前の設定ファイルを作ります。
2. データセット名、観測製品、モデル実験、基準実験、評価期間、入力パスを編集します。
3. 必要な本番用`t*.sh`をコピーし、各スクリプトの
   `benchmark_load_settings`に指定するプロファイル名を新しい名前に変更します。
4. `settings/load.sh`の許可プロファイル一覧にも新しい名前を登録します。
5. 実行前に、設定に対応する観測データ、モデル出力、地図、地点と格子の割当表を
   準備します。

たとえばMatchupスクリプトでは、プロファイル名を指定し、処理段階名はそのまま使います。

```bash
benchmark_load_settings "my_benchmark" "matchup-extract"
```

第2引数は設定プロファイルではなく処理段階を示します。既存スクリプトをコピーする
場合は、通常この値を変更しません。`settings/common.sh`には並列ワーカー数の上限など、
全段階で共有する実行時設定があります。

この手順で利用できるのは、既存コードが対応している観測・モデル形式と処理方法です。
新しい観測形式、モデル出力形式、評価変数に対応するには、Pythonコードなどの追加変更が
必要になることがあります。設定ファイルを追加するだけで未対応機能が使えるようには
なりません。設定項目の詳細は[settings README](settings/README.md)を参照してください。

### 4.2 今後の開発予定

Benchmark_v2は現在、主にGRDCの日流量観測を用いたCaMa-Floodの性能評価を対象としています。今後、以下の機能拡張を予定しています。

- **複数の観測データセットへの対応：** GRDC、USGS、各国の観測網など、複数の観測データを統合したベンチマーク。
- **異なるモデル格子間の比較：** 解像度や河川網の異なるモデル出力を、共通の観測地点に基づいて評価。
- **時間分解能の拡張：** 日単位に加え、時間単位・亜日次の流量データに対応。
- **不連続な衛星観測への対応：** 衛星由来の流量など、時間的には不連続だが空間的に密な観測データの評価への活用。
- **評価変数の拡張：** 流量に加え、河川水位、浸水面積、浸水範囲などのベンチマーク。
- **観測データの品質管理：** 観測品質や地点情報の不確実性を考慮した地点選択・評価。
- **評価指標の拡張：** 洪水ピーク流量、ピーク到達時刻、極端現象などの評価。
- **ベンチマーク実行の自動化：** 多数の実験を効率的に処理・比較するためのワークフロー整備。

これらは今後の開発候補であり、現行バージョンですべて利用できるわけではありません。実装の優先順位や仕様は、利用者からのフィードバックを踏まえて検討します。
