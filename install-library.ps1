$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Set-Location -LiteralPath $PSScriptRoot
$target = Join-Path $PSScriptRoot '.runtime'
$stage = Join-Path $PSScriptRoot '.runtime-install'
$py = Join-Path $stage 'python.exe'
$pth = Join-Path $stage 'python313._pth'
$packages = Join-Path $stage 'Lib\site-packages'
function Get-CheckedFile($url, $name, $sha) {
    $file = Join-Path $stage $name
    if ((Test-Path -LiteralPath $file) -and (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -eq $sha) { return }
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $file -TimeoutSec 180
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $sha) { throw "SHA-256 не совпадает. Файл $name не будет запущен." }
}
try {
    if (Test-Path -LiteralPath $target) { throw 'Папка .runtime уже существует, но запуск не удался. Распакуйте архив в новую папку.' }
    if (-not [Environment]::Is64BitOperatingSystem) { throw 'Требуется Windows x64.' }
    if (-not (Test-Path -LiteralPath $stage)) { [IO.Directory]::CreateDirectory($stage) | Out-Null }
    $lock = [IO.File]::Open((Join-Path $stage 'install.lock'),'OpenOrCreate','ReadWrite','None')
    Write-Host '[1/3] Получаю переносной Python 3.13.15 и проверяю файлы…'
    Get-CheckedFile 'https://www.python.org/ftp/python/3.13.15/python-3.13.15-embed-amd64.zip' 'py.zip' 'd1f04d990aee1253d8569e8e5104e30fa9f5fa830899f14843448872d936a2cf'
    Get-CheckedFile 'https://files.pythonhosted.org/packages/44/3c/d717024885424591d5376220b5e836c2d5293ce2011523c9de23ff7bf068/pip-25.3-py3-none-any.whl' 'pip.whl' '9655943313a94722b7774661c21049070f6bbb0a1516bf02f7c8d5d9201514cd'
    Expand-Archive -LiteralPath (Join-Path $stage 'py.zip') -DestinationPath $stage -Force
    Set-Content -LiteralPath $pth -Encoding ascii -Value @('python313.zip','.','pip.whl')
    Write-Host '[2/3] Скачиваю библиотеки из PyPI. Это может занять несколько минут.'
    & $py -B -m pip --isolated --disable-pip-version-check --no-input install --only-binary=:all: --no-compile --no-cache-dir --no-warn-script-location --upgrade --target $packages --timeout 90 --index-url https://pypi.org/simple -r (Join-Path $PSScriptRoot 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Не удалось скачать библиотеки. Проверьте соединение и повторите запуск.' }
    Write-Host '[3/3] Проверяю запуск…'
    Set-Content -LiteralPath $pth -Encoding ascii -Value @('python313.zip','.','Lib/site-packages','..')
    & $py -B -c 'import streamlit, pandas, numpy, sklearn, matplotlib, joblib, PIL, psycopg; from zoneinfo import ZoneInfo; ZoneInfo(''Asia/Yakutsk'')'
    if ($LASTEXITCODE -ne 0) { throw 'Проверка библиотек завершилась ошибкой.' }
    $lock.Dispose()
    [IO.Directory]::Move($stage, $target)
    Write-Host 'Готово. При следующем запуске интернет не потребуется.'
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host 'Если загрузка недоступна, используйте полный архив для автономного запуска.'
    exit 1
} finally {
    if ($lock) { $lock.Dispose() }
}

