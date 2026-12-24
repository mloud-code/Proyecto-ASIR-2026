$ErrorActionPreference = "Stop"
$RuleName = "Tello_Isolate_Outside_Subnet"
$ProjectDir = "C:\Users\mloud\Desktop\Risala_Al_Mansoura\Entrega_Proyecto_Intermodular_Mohamed_Moussa"

# 1. التحقق من حالة قاعدة العزل (دون تشغيل أي إقلاع أو سكربت طيران تلقائياً)
$rule = Get-NetFirewallRule -DisplayName $RuleName -ErrorAction SilentlyContinue
if (-not $rule) {
    throw "No existe la regla de firewall '$RuleName'."
}

$wifi = (netsh wlan show interfaces) | Select-String "^\s*SSID\s*:\s*(.+)$"
$ssid = if ($wifi) { $wifi.Matches[0].Groups[1].Value.Trim() } else { "" }

if ($ssid -like "TELLO-*") {
    # أثناء الاتصال بالدرون: تأكيد تفعيل العزل الخارجي فقط
    Set-NetFirewallRule -DisplayName $RuleName -Enabled True
    Write-Host "[OK] Conectado a '$ssid': $RuleName activada. Ejecuta tello_patio_demo.py manualmente si procede."
    return
}

# 2. خارج شبكة الدرون: إطفاء العزل الخارجي لاستعادة الإنترنت
if ($rule.Enabled) {
    Set-NetFirewallRule -DisplayName $RuleName -Enabled False
    Write-Host "[OK] $RuleName desactivada para recuperar internet."
}

# 3. التحقق من GEMINI_API_KEY والاتصال بالمنفذ 443 قبل معالجة الطابور
$apiKey = [Environment]::GetEnvironmentVariable("GEMINI_API_KEY", "User")
if ([string]::IsNullOrWhiteSpace($apiKey)) {
    $apiKey = $env:GEMINI_API_KEY
}
if ([string]::IsNullOrWhiteSpace($apiKey)) {
    Write-Warning "GEMINI_API_KEY no configurada; se omite procesar_cola_gemini.py."
    return
}

$online = $false
for ($i = 0; $i -lt 6; $i++) {
    try {
        $client = New-Object System.Net.Sockets.TcpClient
        $async = $client.BeginConnect("generativelanguage.googleapis.com", 443, $null, $null)
        if ($async.AsyncWaitHandle.WaitOne(2000, $false) -and $client.Connected) {
            $online = $true
        }
        $client.Close()
    }
    catch {
        $online = $false
    }
    if ($online) { break }
    Start-Sleep -Seconds 3
}

if (-not $online) {
    Write-Warning "Sin acceso TCP 443 a Gemini; pendiente para Task Scheduler."
    return
}

Set-Location $ProjectDir
python .\scripts\procesar_cola_gemini.py