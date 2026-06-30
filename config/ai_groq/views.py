from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.db import connection  
from django.conf import settings
import json

from groq import Groq

client = Groq(api_key=settings.GROQ_API_KEY)

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_session(request):
    user = request.user
    title = request.data.get("title", "New Chat")

    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO chat_sessions (user_id, title)
            VALUES (%s, %s)
            RETURNING chat_session_id, title, created_at
        """, [user.user_id, title])

        session = cursor.fetchone()

    return Response({ "chat_session_id": session[0], "title": session[1], "created_at": session[2] })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_messages(request, session_id):
    user = request.user

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT chat_id, input_chat, type_chat, created_at
            FROM tbl_chat
            WHERE chat_session_id = %s AND user_id = %s
            ORDER BY created_at ASC
        """, [session_id, user.user_id])

        rows = cursor.fetchall()

    data = [
        {
            "chat_id": r[0],
            "message": r[1],
            "type": r[2],
            "created_at": r[3]
        }
        for r in rows
    ]

    return Response(data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def list_sessions(request):
    user = request.user

    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT chat_session_id, title, created_at
            FROM chat_sessions
            WHERE user_id = %s
            ORDER BY created_at DESC
        """, [user.user_id])

        rows = cursor.fetchall()

    data = [
        {
            "chat_session_id": r[0],
            "title": r[1],
            "created_at": r[2]
        }
        for r in rows
    ]

    return Response(data)

def get_company_context():
    context = {}

    try:
        with connection.cursor() as cursor:

            # Company
            cursor.execute("""
                SELECT company_name, company_type, city, country
                FROM companies
                LIMIT 20
            """)
            context["companies"] = [
                {
                    "company_name": row[0],
                    "company_type": row[1],
                    "city": row[2],
                    "country": row[3],
                }
                for row in cursor.fetchall()
            ]

            # Departments
            cursor.execute("""
                SELECT department_name, manager_name
                FROM departments
            """)
            context["departments"] = [
                {
                    "department_name": row[0],
                    "manager_name": row[1],
                }
                for row in cursor.fetchall()
            ]

            # Employees
            cursor.execute("""
                SELECT full_name, position, status
                FROM employees
                LIMIT 100
            """)
            context["employees"] = [
                {
                    "full_name": row[0],
                    "position": row[1],
                    "status": row[2],
                }
                for row in cursor.fetchall()
            ]

            # Vessels
            cursor.execute("""
                SELECT vessel_name, vessel_type, vessel_status
                FROM vessels
            """)
            context["vessels"] = [
                {
                    "vessel_name": row[0],
                    "vessel_type": row[1],
                    "vessel_status": row[2],
                }
                for row in cursor.fetchall()
            ]

            # Certificates
            cursor.execute("""
                SELECT certificate_name, expiry_date
                FROM vessel_certificates
                LIMIT 100
            """)
            context["certificates"] = [
                {
                    "certificate_name": row[0],
                    "expiry_date": str(row[1]),
                }
                for row in cursor.fetchall()
            ]

            # Ports
            cursor.execute("""
                SELECT port_name, city, country
                FROM ports
            """)
            context["ports"] = [
                {
                    "port_name": row[0],
                    "city": row[1],
                    "country": row[2],
                }
                for row in cursor.fetchall()
            ]

            # Vendors
            cursor.execute("""
                SELECT vendor_name, vendor_type
                FROM vendors
            """)
            context["vendors"] = [
                {
                    "vendor_name": row[0],
                    "vendor_type": row[1],
                }
                for row in cursor.fetchall()
            ]

            # Schedules
            cursor.execute("""
                SELECT
                    departure_date,
                    arrival_date,
                    status
                FROM vessel_schedules
                LIMIT 100
            """)
            context["schedules"] = [
                {
                    "departure_date": str(row[0]),
                    "arrival_date": str(row[1]),
                    "status": row[2],
                }
                for row in cursor.fetchall()
            ]

    except Exception as e:
        print("Context Error:", e)

    return context

def get_chat_history(session_id, user_id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT input_chat, type_chat
            FROM tbl_chat
            WHERE chat_session_id = %s
            AND user_id = %s
            ORDER BY created_at DESC
            LIMIT 10
        """, [session_id, user_id])

        rows = cursor.fetchall()

    messages = []

    for row in reversed(rows):

        role = "assistant"

        if row[1] == "user":
            role = "user"

        messages.append({
            "role": role,
            "content": row[0]
        })

    return messages

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def chat_ai(request):
    message = request.data.get("message")
    session_id = request.data.get("session_id")

    if not message:
        return Response({"message": "Message tidak boleh kosong"}, status=400)

    user = request.user

    # Ambil history sebelum menyimpan pesan baru
    history = []

    if session_id:
        history = get_chat_history(
            session_id,
            user.user_id
        )

    try:
        # 1. kalau session tidak ada → buat baru
        if not session_id:
            with connection.cursor() as cursor:
                cursor.execute("""
                    INSERT INTO chat_sessions (user_id, title)
                    VALUES (%s, %s)
                    RETURNING chat_session_id
                """, [user.user_id, message[:30]])

                session_id = cursor.fetchone()[0]

        # 2. simpan pesan user
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO tbl_chat (chat_session_id, user_id, input_chat, type_chat)
                VALUES (%s, %s, %s, %s)
            """, [session_id, user.user_id, message, "user"])

        # 3. kirim ke AI
        company_context = get_company_context()

        system_prompt = f"""
        Kamu adalah Maritime ERP AI Assistant.

        Nama user:
        {user.employee_name}

        Kamu memiliki akses ke data internal perusahaan maritime.

        Data yang tersedia:

        - Data perusahaan
        - Data kapal
        - Data departemen
        - Data karyawan
        - Data sertifikat kapal
        - Data pelabuhan
        - Data vendor
        - Data jadwal pelayaran

        ATURAN PENTING:

        1. Jawab berdasarkan DATA INTERNAL yang diberikan.
        2. Jangan mengarang data.
        3. Jika data tidak ditemukan jawab:
        "Data tersebut tidak ditemukan dalam sistem."
        4. Jangan membuat nama karyawan, kapal, vendor, atau perusahaan yang tidak ada.
        5. Jika user meminta daftar data, tampilkan dalam format tabel markdown.
        6. Jika user meminta jumlah data, hitung berdasarkan data yang tersedia.
        7. Jika user meminta ringkasan, buat ringkasan profesional.
        8. Gunakan Bahasa Indonesia.
        9. Untuk pertanyaan lanjutan gunakan konteks percakapan sebelumnya.
        10. Jika pertanyaan berada di luar data perusahaan, tetap bantu jawab sebagai AI Assistant umum.

        DATA INTERNAL:

        {json.dumps(company_context, default=str)}
        """

        messages = [
            {
                "role": "system",
                "content": system_prompt
            }
        ]

        # history lama
        messages.extend(history)

        # pesan user terbaru
        messages.append({
            "role": "user",
            "content": message
        })

        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=messages,
            temperature=0.2,
            max_tokens=1500,
            top_p=0.9
        )

        reply = completion.choices[0].message.content

        # 4. simpan reply AI
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO tbl_chat (chat_session_id, user_id, input_chat, type_chat)
                VALUES (%s, %s, %s, %s)
            """, [session_id, user.user_id, reply, "ai"])

        return Response({ "reply": reply, "session_id": session_id })
    except Exception as e: return Response({ "message": "Error AI", "error": str(e) }, status=500)