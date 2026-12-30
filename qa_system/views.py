
from django.shortcuts import render, redirect
from django.views.decorators.http import require_http_methods
from django.views.decorators.cache import never_cache
from django.core.files.base import ContentFile
from django.conf import settings
from pathlib import Path
import hashlib

from .models import KnowledgeItem
from .neural_model import predict_answer


def get_file_hash(file_object):
    """Generate a SHA256 hash for an uploaded image."""
    return hashlib.sha256(file_object).hexdigest()


@never_cache
@require_http_methods(["GET", "POST"])
def home(request):

    result = None
    error = None
    result_type = None
    similarity = None

    # PROCESS QUESTION OR IMAGE
    if request.method == "POST":

        # TEXT QUESTION
        if request.POST.get("action") == "ask_text":

            user_question = request.POST.get(
                "question", ""
            ).strip()

            if not user_question:
                error = "Please enter a question."

            else:
                prediction = predict_answer(user_question)

                if prediction.get("success"):
                    result = prediction["answer"]
                    similarity = prediction.get("similarity")
                    result_type = "text"

                else:
                    error = prediction.get(
                        "message",
                        "Sorry, I could not recognize your question."
                    )

        # IMAGE QUESTION
        elif request.POST.get("action") == "ask_image":

            uploaded_image = request.FILES.get("leader_image")

            if not uploaded_image:
                error = "Please upload a photograph."

            elif uploaded_image.size > 5 * 1024 * 1024:
                error = "Image must not exceed 5 MB."

            else:
                try:
                    uploaded_bytes = uploaded_image.read()

                    uploaded_hash = get_file_hash(uploaded_bytes)

                    image_records = KnowledgeItem.objects.filter(
                        question_type="image"
                    ).exclude(image="")

                    matched_record = None

                    for record in image_records:

                        with record.image.open("rb") as stored_file:
                            stored_bytes = stored_file.read()

                        if get_file_hash(stored_bytes) == uploaded_hash:
                            matched_record = record
                            break

                    if matched_record:
                        result = matched_record.answer
                        result_type = "image"

                    else:
                        error = (
                            "This image does not match an enrolled "
                            "reference image. Please upload the original "
                            "training photograph."
                        )

                except Exception:
                    error = "Unable to process the uploaded image."

        # SAVE THE RESPONSE TEMPORARILY IN THE SESSION
        request.session["siasaai_response"] = {
            "result": result,
            "error": error,
            "result_type": result_type,
            "similarity": similarity,
        }

        # REDIRECT TO THE SAME PAGE
        # This prevents the browser from resubmitting the question
        return redirect(request.path)

    # GET REQUEST
    # Retrieve the response once, then immediately remove it
    response = request.session.pop("siasaai_response", None)

    if response:

        result = response.get("result")
        error = response.get("error")
        result_type = response.get("result_type")
        similarity = response.get("similarity")

    # DISPLAY THE HOMEPAGE
    return render(
        request,
        "qa_system/home.html",
        {
            "result": result,
            "error": error,
            "result_type": result_type,
            "similarity": similarity,
        }
    )
