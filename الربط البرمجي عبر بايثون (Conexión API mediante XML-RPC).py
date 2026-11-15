import xmlrpc.client

# 1. بيانات الاتصال بخادم Odoo الخاص بك
url = 'https://castinnova.odoo.com'
db = 'castinnova_db'
username = 'tu_correo@castinnova.com'
password = 'tu_api_key_o_contraseña' # يُنصح دائماً باستخدام API Key وليس كلمة المرور

def obtener_cliente_por_mac(mac_buscada):
    try:
        # 2. تسجيل الدخول إلى Odoo
        common = xmlrpc.client.ServerProxy('{}/xmlrpc/2/common'.format(url))
        uid = common.authenticate(db, username, password, {})

        if not uid:
            return "Error de autenticación con Odoo"

        models = xmlrpc.client.ServerProxy('{}/xmlrpc/2/object'.format(url))

        # 3. الاستعلام: ابحث في جدول المعدات عن الـ MAC واجلب اسم المعدة واسم العميل
        resultado = models.execute_kw(
            db, uid, password,
            'maintenance.equipment', 'search_read',
            [[['x_mac_address', '=', mac_buscada]]],
            {'fields': ['name', 'partner_id'], 'limit': 1}
        )

        # 4. معالجة النتيجة
        if resultado:
            equipo_nombre = resultado[0]['name']
            # Odoo devuelve el cliente (partner_id) como una lista: [ID, "Nombre del Cliente"]
            cliente_nombre = resultado[0]['partner_id'][1] if resultado[0]['partner_id'] else "Sin cliente asignado"
            
            return cliente_nombre
        else:
            return "Dispositivo no registrado en Odoo"

    except Exception as e:
        return f"Error de red: {e}"

# ==========================================
# مثال على كيفية عملها داخل السكريبت الخاص بك:
# ==========================================
# mac_detectada = "60:60:1F:A3:B2:C1"
# cliente_real = obtener_cliente_por_mac(mac_detectada)
# print(f"El dispositivo pertenece a: {cliente_real}")