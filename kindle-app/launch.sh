#!/bin/sh
# Lanzador KUAL / Mesquite WAF para BRÚJULA
# Copiar /kindle-app/ completo en /mnt/us/extensions/brujula/app/
# Copiar menu.json y launch.sh en /mnt/us/extensions/brujula/

PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:$PATH"
export PATH

EXT_DIR="/mnt/us/extensions/brujula"
APP_DIR="${EXT_DIR}/app"
WAF_URI="file://${APP_DIR}/"
WAF_ID="com.brujula.app"
APPREG_DB="/var/local/appreg.db"
LOG_FILE="${EXT_DIR}/brujula.log"

log_msg() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" >> "$LOG_FILE"
}

log_msg "Iniciando Brújula (${WAF_ID})..."

if [ -f "$APPREG_DB" ] && command -v sqlite3 >/dev/null 2>&1; then
    sqlite3 "$APPREG_DB" <<SQL >>"$LOG_FILE" 2>&1
BEGIN;
DELETE FROM properties WHERE handlerId = '${WAF_ID}';
INSERT OR REPLACE INTO handlerIds (handlerId) VALUES ('${WAF_ID}');
INSERT OR REPLACE INTO properties (handlerId, name, value) VALUES ('${WAF_ID}', 'command', '/usr/bin/mesquite -l ${WAF_ID} -c ${WAF_URI}');
INSERT OR REPLACE INTO properties (handlerId, name, value) VALUES ('${WAF_ID}', 'framework', '');
INSERT OR REPLACE INTO properties (handlerId, name, value) VALUES ('${WAF_ID}', 'unloadPolicy', 'unloadOnPause');
INSERT OR REPLACE INTO properties (handlerId, name, value) VALUES ('${WAF_ID}', 'supportedOrientation', 'U');
COMMIT;
SQL
fi

if command -v lipc-set-prop >/dev/null 2>&1; then
    if lipc-set-prop com.lab126.appmgrd start "app://${WAF_ID}" >>"$LOG_FILE" 2>&1; then
        log_msg "Lanzado via appmgrd."
        exit 0
    fi
fi

log_msg "Fallback directo a /usr/bin/mesquite..."
/usr/bin/mesquite -l "${WAF_ID}" -c "${WAF_URI}" >>"$LOG_FILE" 2>&1 </dev/null &
