
import re

from app.utils.database import get_db_connection


# Kata umum yang tidak terlalu membantu pencarian
STOPWORDS = {
    "apa", "apakah", "bagaimana", "gimana", "cara",
    "yang", "dan", "atau", "di", "ke", "dari",
    "untuk", "pada", "dengan", "saya", "aku",
    "kamu", "kampus", "tolong", "dong", "ya",
    "ini", "itu", "bisa", "kah", "adalah"
}


def normalize_text(text):
    """Membersihkan teks agar lebih mudah dibandingkan."""
    if not text:
        return ""

    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def extract_keywords(question):
    """Mengambil kata penting dari pertanyaan."""
    normalized = normalize_text(question)

    words = normalized.split()

    keywords = [
        word for word in words
        if len(word) > 1 and word not in STOPWORDS
    ]

    return list(dict.fromkeys(keywords))


def calculate_score(question_keywords, item):
    """Menghitung kecocokan pertanyaan dengan Knowledge Base."""
    title = normalize_text(item.get("title"))
    content = normalize_text(item.get("content"))
    keywords = normalize_text(item.get("keywords"))

    score = 0

    for word in question_keywords:
        if word in title.split():
            score += 5

        if word in keywords.split():
            score += 4

        if word in content.split():
            score += 1

    # Bonus jika seluruh frasa pertanyaan terdapat di judul
    normalized_question = normalize_text(" ".join(question_keywords))

    if normalized_question and normalized_question in title:
        score += 5

    return score


def search_knowledge(question, limit=5):
    """
    Mencari pengetahuan yang sudah disetujui admin.

    Hanya Knowledge Base berstatus approved
    dan kategori aktif yang dapat digunakan.
    """
    question_keywords = extract_keywords(question)

    if not question_keywords:
        return []

    connection = get_db_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT
                    k.id,
                    k.category_id,
                    k.title,
                    k.content,
                    k.keywords,
                    c.name AS category_name
                FROM knowledge_items k
                LEFT JOIN categories c
                    ON c.id = k.category_id
                WHERE
                    k.status = 'approved'
                    AND (
                        k.category_id IS NULL
                        OR c.is_active = 1
                    )
                ORDER BY k.updated_at DESC
                LIMIT 300
            """)

            knowledge_items = cursor.fetchall()

            scored_items = []

            for item in knowledge_items:
                score = calculate_score(
                    question_keywords,
                    item
                )

                if score > 0:
                    item["score"] = score
                    scored_items.append(item)

            scored_items.sort(
                key=lambda item: item["score"],
                reverse=True
            )

            results = scored_items[:limit]

            if not results:
                return []

            # Ambil referensi sumber untuk hasil pencarian
            knowledge_ids = [
                item["id"] for item in results
            ]

            placeholders = ", ".join(
                ["%s"] * len(knowledge_ids)
            )

            cursor.execute(f"""
                SELECT
                    ksr.knowledge_id,
                    ksr.page_number,
                    ksr.section_name,
                    ins.title AS source_title,
                    ins.source_type,
                    ins.source_url
                FROM knowledge_source_references ksr
                INNER JOIN information_sources ins
                    ON ins.id = ksr.source_id
                WHERE
                    ksr.knowledge_id IN ({placeholders})
                    AND ins.status = 'approved'
            """, tuple(knowledge_ids))

            references = cursor.fetchall()

            reference_map = {}

            for reference in references:
                knowledge_id = reference["knowledge_id"]

                reference_map.setdefault(
                    knowledge_id, []
                ).append(reference)

            # Masukkan referensi ke setiap hasil
            for item in results:
                item["references"] = reference_map.get(
                    item["id"], []
                )

            return results

    finally:
        connection.close()
