#!/bin/bash
# Prepara una EC2 Ubuntu para correr el flujo (Mosquitto + Kafka + MongoDB + puentes).
# Se usa como "user data" al crear la instancia, o a mano con: sudo bash instalar_servidor.sh
set -e

# 2 GB de swap: Kafka y Mongo no caben cómodos en 1 GB de RAM (t3.micro)
if [ ! -f /swapfile ]; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

# Docker + Python
apt-get update -y
apt-get install -y docker.io docker-compose-v2 python3-pip python3-venv
systemctl enable --now docker
usermod -aG docker ubuntu

mkdir -p /opt/iot-carga && chown ubuntu:ubuntu /opt/iot-carga
echo "Servidor listo. Copiar la carpeta flujo-datos/ a /opt/iot-carga y correr docker compose up -d" > /opt/iot-carga/LEEME.txt
