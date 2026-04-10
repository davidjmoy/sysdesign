from flask import Blueprint, request, jsonify
from wellarchitected.review import (
    get_pillars, get_questions, create_review, get_review,
    list_reviews, save_answer, score_review, PILLARS,
)

wa_bp = Blueprint("wellarchitected", __name__)


@wa_bp.route("/api/pillars")
def api_pillars():
    """List all Azure WAF pillars
    ---
    tags:
      - Well-Architected
    responses:
      200:
        description: Pillar metadata
    """
    return jsonify(get_pillars())


@wa_bp.route("/api/pillars/<pillar_id>/questions")
def api_questions(pillar_id):
    """Get questions for a pillar
    ---
    tags:
      - Well-Architected
    parameters:
      - in: path
        name: pillar_id
        type: string
        required: true
    responses:
      200:
        description: List of questions
      404:
        description: Pillar not found
    """
    qs = get_questions(pillar_id)
    if qs is None:
        return jsonify({"error": "Pillar not found"}), 404
    return jsonify(qs)


@wa_bp.route("/api/reviews", methods=["POST"])
def api_create_review():
    """Create a new workload review
    ---
    tags:
      - Well-Architected
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          properties:
            workload_name:
              type: string
            description:
              type: string
    responses:
      201:
        description: Review created
    """
    data = request.get_json(force=True)
    name = data.get("workload_name", "").strip()
    if not name:
        return jsonify({"error": "workload_name is required"}), 400
    review = create_review(name, data.get("description", ""))
    return jsonify(review), 201


@wa_bp.route("/api/reviews")
def api_list_reviews():
    """List all reviews
    ---
    tags:
      - Well-Architected
    responses:
      200:
        description: List of reviews
    """
    return jsonify(list_reviews())


@wa_bp.route("/api/reviews/<review_id>")
def api_get_review(review_id):
    """Get a single review
    ---
    tags:
      - Well-Architected
    parameters:
      - in: path
        name: review_id
        type: string
        required: true
    responses:
      200:
        description: Review data
      404:
        description: Not found
    """
    r = get_review(review_id)
    if not r:
        return jsonify({"error": "Review not found"}), 404
    return jsonify(r)


@wa_bp.route("/api/reviews/<review_id>/answer", methods=["POST"])
def api_save_answer(review_id):
    """Save an answer
    ---
    tags:
      - Well-Architected
    parameters:
      - in: path
        name: review_id
        type: string
        required: true
      - in: body
        name: body
        required: true
        schema:
          type: object
          properties:
            question_id:
              type: string
            answer:
              type: string
              enum: [yes, no, partial, na]
            note:
              type: string
    responses:
      200:
        description: Answer saved
    """
    data = request.get_json(force=True)
    qid = data.get("question_id", "")
    answer = data.get("answer", "")
    note = data.get("note", "")
    result = save_answer(review_id, qid, answer, note)
    if result is None:
        return jsonify({"error": "Invalid review or answer"}), 400
    return jsonify({"status": "saved"})


@wa_bp.route("/api/reviews/<review_id>/answers", methods=["POST"])
def api_save_answers_bulk(review_id):
    """Save multiple answers at once
    ---
    tags:
      - Well-Architected
    parameters:
      - in: path
        name: review_id
        type: string
        required: true
      - in: body
        name: body
        required: true
        schema:
          type: object
          properties:
            answers:
              type: object
            notes:
              type: object
    responses:
      200:
        description: Answers saved
    """
    data = request.get_json(force=True)
    answers = data.get("answers", {})
    notes = data.get("notes", {})
    saved = 0
    for qid, ans in answers.items():
        note = notes.get(qid, "")
        result = save_answer(review_id, qid, ans, note)
        if result is not None:
            saved += 1
    return jsonify({"status": "saved", "count": saved})


@wa_bp.route("/api/reviews/<review_id>/score")
def api_score(review_id):
    """Get review scores and recommendations
    ---
    tags:
      - Well-Architected
    parameters:
      - in: path
        name: review_id
        type: string
        required: true
    responses:
      200:
        description: Scores and recommendations
      404:
        description: Not found
    """
    result = score_review(review_id)
    if result is None:
        return jsonify({"error": "Review not found"}), 404
    return jsonify(result)


@wa_bp.route("/api/allquestions")
def api_all_questions():
    """Get all pillars with their questions (for offline/single-load UI)
    ---
    tags:
      - Well-Architected
    responses:
      200:
        description: All pillar data
    """
    return jsonify(PILLARS)
