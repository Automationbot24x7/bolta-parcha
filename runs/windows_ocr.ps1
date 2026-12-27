# Reads page pictures with the OCR that is built into Windows.
# This is the engine NVDA (the free screen reader) calls when a user presses NVDA+R on a picture,
# so it is what a blind student has today on an ordinary laptop.
#
#   powershell -NoProfile -File baselines\windows_ocr.ps1 -In <folder of png/jpg> -Out <folder for txt>
param([Parameter(Mandatory=$true)][string]$In, [Parameter(Mandatory=$true)][string]$Out, [string]$Lang = "en-US")
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$null = [Windows.Globalization.Language, Windows.Foundation, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq "AsTask" -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq "IAsyncOperation``1" })[0]
function Wait-Op($op, $type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(); $t.Result }

$language = New-Object Windows.Globalization.Language $Lang
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($language)
if ($null -eq $engine) { $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages() }
if ($null -eq $engine) { throw "No Windows OCR language is installed" }
New-Item -ItemType Directory -Force $Out | Out-Null
$sw = [Diagnostics.Stopwatch]::StartNew(); $n = 0
foreach ($f in Get-ChildItem $In -File | Where-Object { $_.Extension -in ".png", ".jpg", ".jpeg" } | Sort-Object Name) {
    $file = Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($f.FullName)) ([Windows.Storage.StorageFile])
    $stream = Wait-Op ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $dec = Wait-Op ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bmp = Wait-Op ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $res = Wait-Op ($engine.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
    $lines = ($res.Lines | ForEach-Object { $_.Text }) -join "`n"
    [IO.File]::WriteAllText((Join-Path $Out ($f.BaseName + ".txt")), $lines, (New-Object Text.UTF8Encoding $false))
    $stream.Dispose(); $n++
}
"{0} pages in {1:N1} s with Windows OCR ({2})" -f $n, $sw.Elapsed.TotalSeconds, $engine.RecognizerLanguage.LanguageTag
