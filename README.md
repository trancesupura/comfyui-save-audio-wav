# ComfyUI Save Audio (WAV)

[English](#english) | [日本語](#%E6%97%A5%E6%9C%AC%E8%AA%9E)

---

<a id="english"></a>

## English

A lightweight custom node for ComfyUI that saves standard `AUDIO` outputs as **`.wav`** files in **16-bit PCM**, **24-bit PCM**, or **32-bit IEEE float** format with zero external audio library dependencies.

### Features

* **3 WAV Formats (`bit_depth`)**:
  * `16-bit PCM`: Compact and widely compatible standard PCM (`±1.0` clipped, symmetric `±32767` scaling).
  * `24-bit PCM` *(default)*: High-precision integer PCM ideal for final masters and video editing tools such as DaVinci Resolve.
  * `32-bit float`: IEEE 754 float32 preserving headroom above `0 dBFS` (`±1.0`) without clipping—useful for downstream mastering or further level adjustments.
* **Zero Extra Dependencies**: Built using only Python's standard library (`os`, `struct`, `uuid`), `numpy`, and `torch` (no `soundfile`, `torchaudio`, or `ffmpeg` required).
* **Safe & Spec-Compliant Output**:
  * Automatically outputs a `WAVE_FORMAT_EXTENSIBLE` (`0xFFFE`) header for 3+ channel audio and includes a `fact` chunk for IEEE float / extensible formats.
  * Properly pads odd-byte `data` chunks and safely replaces `NaN` / `Inf` values (`0.0` / `±1.0`).
  * Uses atomic writes via temporary files and increments file counters based on existing `.wav` files to prevent overwriting.
  * Blocks path traversal outside ComfyUI's `output` directory and checks the 4 GiB RIFF size limit.
* **Pass-Through & Browser Preview**: Outputs both `audio` (pass-through) and `filepath` (`STRING`), and returns `ui.audio` metadata so supported browsers can preview saved audio right on the node.

### Installation

#### Option 1: ComfyUI Manager / Custom Nodes Manager (Recommended)

1. Open ComfyUI and navigate to **Manager** → **Custom Nodes Manager**.
2. Search for **`Save Audio (WAV)`** (you can also search by package ID **`comfyui-save-audio-wav`** or publisher **`trance-supura`**).
3. Click **Install** on **Save Audio (WAV)** (`trance-supura`) and wait for installation to complete.
4. **Restart ComfyUI** and reload your browser tab.

> **Tip:** If it does not appear in search results yet, refresh the node list in ComfyUI Manager and search again. You can also install it via **Install via Git URL** (if available in your Manager version) using: `https://github.com/trancesupura/comfyui-save-audio-wav.git`

#### Option 2: Git Clone (Manual)

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/trancesupura/comfyui-save-audio-wav.git
```

Restart ComfyUI after installation.

### Node Reference

#### Inputs

| Input | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `audio` | `AUDIO` | — | ComfyUI standard `AUDIO` input (`waveform` + `sample_rate`). Automatically normalizes 1D–3D tensors to `(B, C, T)`. |
| `filename_prefix` | `STRING` | `audio/ComfyUI` | Output subfolder and filename prefix relative to ComfyUI's `output` directory. |
| `bit_depth` | `16-bit PCM` / `24-bit PCM` / `32-bit float` | `24-bit PCM` | Output WAV bit depth and encoding format. |

#### Outputs

| Output | Type | Description |
| :--- | :--- | :--- |
| `audio` | `AUDIO` | Pass-through of the input `AUDIO` data. |
| `filepath` | `STRING` | Full path of the saved `.wav` file (newline-separated when saving a batch). |

### Notes

* **Choosing a Bit Depth**: Even if your source file is `16-bit PCM`, saving as **`24-bit PCM`** (or **`32-bit float`**) after mixing or gain adjustments in ComfyUI preserves the fine `float32` calculation results without unnecessary quantization loss.
* **0 dBFS & Clipping**: `16-bit PCM` and `24-bit PCM` clip samples exceeding `±1.0` (`0 dBFS`). Keep peaks below `0 dBFS` (e.g. `-1.0 dB` to `-0.2 dB`) or use **`32-bit float`** when preserving peaks above `0 dBFS`.
* **Browser Preview**: Some browsers cannot play `24-bit PCM` or `32-bit float` `.wav` files directly in the node's `<audio>` player. The saved `.wav` files themselves remain fully readable in DAWs and editors such as DaVinci Resolve or VLC.

### License

MIT License

---

<a id="日本語"></a>

## 日本語

ComfyUI 標準の `AUDIO` 出力を、外部音声ライブラリ依存なしで **16-bit PCM** / **24-bit PCM** / **32-bit IEEE float** の **`.wav`** ファイルとして保存できる軽量カスタムノードです。

### 主な機能

* **3 つの WAV 形式に対応（`bit_depth`）**：
  * `16-bit PCM`：軽量で互換性の高い標準形式（`±1.0` でクリップ、`±32767` の対称スケーリング）。
  * `24-bit PCM`（既定）：高音質で扱いやすく、DaVinci Resolve などの動画編集ソフトへ渡すマスター用途に最適。
  * `32-bit float`：IEEE 754 float32 形式で `0 dBFS`（`±1.0`）を超える波形もクリップせずそのまま保持。後段での音量・EQ 調整向け。
* **外部依存ゼロ**：Python 標準ライブラリ（`os` / `struct` / `uuid`）＋ `numpy` ＋ `torch` のみで動作します（`soundfile` / `torchaudio` / `ffmpeg` 不要）。
* **仕様準拠 & 安全なファイル書き込み**：
  * 3ch 以上の音声では `WAVE_FORMAT_EXTENSIBLE`（`0xFFFE`）ヘッダーを出力し、IEEE float / extensible 形式には `fact` チャンクを付与します。
  * 奇数バイト長の `data` チャンク末尾パディングや、`NaN` / `Inf` の安全な置換（`0.0` / `±1.0`）に対応。
  * 一時ファイル経由の原子書き込み（`os.replace`）と、既存の `.wav` を確認した連番インクリメントにより上書きを防止します。
  * `output` ディレクトリ外へのパストラバーサル防止および 4 GiB RIFF 上限チェックを搭載。
* **パススルー出力 & 試聴対応**：`audio`（パススルー）と `filepath`（保存パス）を出力し、`ui.audio` を返すため対応ブラウザではノード上でそのまま試聴できます。

### インストール方法

#### 方法 1：ComfyUI Manager（カスタムノードマネージャー）からインストール（推奨）

1. ComfyUI を開き、メニューから **Manager** → **Custom Nodes Manager** を開きます。
2. 検索欄に **`Save Audio (WAV)`** と入力します（パッケージ ID の **`comfyui-save-audio-wav`** やパブリッシャー名の **`trance-supura`** でも検索できます）。
3. 表示された **Save Audio (WAV)**（作成者：`trance-supura`）の **Install** をクリックし、完了まで待ちます。
4. **ComfyUI を再起動**し、ブラウザのタブを再読み込みします。

> **補足：** 検索結果に出てこない場合は、ComfyUI Manager でノード一覧を更新してから再度検索してください。また、お使いの Manager バージョンに **Install via Git URL** がある場合は、以下の URL を入力して導入することもできます： `https://github.com/trancesupura/comfyui-save-audio-wav.git`

#### 方法 2：手動インストール（Git Clone）

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/trancesupura/comfyui-save-audio-wav.git
```

配置後、ComfyUI を再起動してください。

### パラメータ一覧

#### 入力

| 項目名 | 型 / 選択肢 | 既定値 | 説明 |
| :--- | :--- | :--- | :--- |
| `audio` | `AUDIO` | — | ComfyUI 標準の `AUDIO` 入力（`waveform` + `sample_rate`）。1〜3 次元テンソルを自動で `(B, C, T)` に正規化します。 |
| `filename_prefix` | `STRING` | `audio/ComfyUI` | ComfyUI の `output` フォルダ基準の保存先サブフォルダとファイル名プレフィックス。 |
| `bit_depth` | `16-bit PCM` / `24-bit PCM` / `32-bit float` | `24-bit PCM` | 保存する WAV ファイルのビット深度・エンコード形式。 |

#### 出力

| 項目名 | 型 | 説明 |
| :--- | :--- | :--- |
| `audio` | `AUDIO` | 入力された `AUDIO` データのパススルー出力。 |
| `filepath` | `STRING` | 保存された `.wav` ファイルのフルパス（バッチ時は改行区切り）。 |

### 補足

* **ビット深度の選び方**：元ファイルが `16-bit PCM` であっても、ComfyUI 内でミキシングやゲイン調整（`float32` 処理）を行った後は **`24-bit PCM`**（または **`32-bit float`**）で保存すると丸め誤差を抑えて結果を残せます。
* **`0 dBFS` とクリッピング**：`16-bit PCM` / `24-bit PCM` では `±1.0`（`0 dBFS`）を超えた部分が切り捨てられて音割れします。ピークを `0 dBFS` 未満（例：`-1.0 dB`〜`-0.2 dB`）に収めるか、超過を保持したい場合は **`32-bit float`** を選択してください。
* **ブラウザ上での試聴**：ブラウザや環境によっては `24-bit PCM` / `32-bit float` の `.wav` をノード上の `<audio>` プレイヤーで再生できない場合があります。その場合でも、保存された `.wav` ファイル自体は DaVinci Resolve Studio や VLC などで問題なく開けます。

### ライセンス

MIT License