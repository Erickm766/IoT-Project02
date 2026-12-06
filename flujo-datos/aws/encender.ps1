# Enciende el servidor de AWS, muestra la IP nueva y deja entrar a tu IP actual a SSH y Mongo.
# Uso (desde la carpeta flujo-datos\aws):  powershell -ExecutionPolicy Bypass -File encender.ps1
$id = "i-08fd998ee9fddfbe6"; $sg = "sg-0ec73ff9db9fb04ea"
aws ec2 start-instances --instance-ids $id | Out-Null
Write-Host "Encendiendo servidor..."
aws ec2 wait instance-running --instance-ids $id
$ip = aws ec2 describe-instances --instance-ids $id --query "Reservations[0].Instances[0].PublicIpAddress" --output text
$mia = (Invoke-RestMethod https://checkip.amazonaws.com).Trim()
foreach ($puerto in 22, 27017) {
    aws ec2 authorize-security-group-ingress --group-id $sg --protocol tcp --port $puerto --cidr "$mia/32" 2>$null | Out-Null
}
$f = Join-Path $PSScriptRoot "CONEXION_PRIVADA.txt"
$ipf = Join-Path $PSScriptRoot "ip_actual.txt"
$vieja = if (Test-Path $ipf) { (Get-Content $ipf).Trim() } else { "67.202.9.52" }
if ((Test-Path $f) -and $vieja -ne $ip) { (Get-Content $f -Raw).Replace($vieja, $ip) | Set-Content $f -Encoding utf8 }
Set-Content $ipf $ip
Write-Host "`nServidor encendido. IP NUEVA: $ip" -ForegroundColor Green
Write-Host "Tu IP ($mia) ya puede entrar a SSH y Mongo. CONEXION_PRIVADA.txt actualizado."
Write-Host "Pasale la IP nueva a Erick (MQTT_HOST) y a Dylan (MONGO_URI). Los servicios arrancan solos en ~1 minuto."
