
import random
import string
from pathlib import Path

import joblib
import numpy as np

from django.conf import settings

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neural_network import MLPClassifier
from sklearn.metrics.pairwise import cosine_similarity

from .models import KnowledgeItem


# Location where the trained neural network is saved
MODEL_PATH = Path(__file__).resolve().parent / "neuroanswer_model.joblib"


def create_typo(text):
    """
    Create small spelling mistakes for training.
    Examples:
    president -> presdent
    parliament -> parliment
    """

    words = text.split()

    possible_words = [
        i for i, word in enumerate(words)
        if len(word) >= 5 and word.isalpha()
    ]

    if not possible_words:
        return text

    index = random.choice(possible_words)
    word = words[index]

    operation = random.choice([
        "delete",
        "swap",
        "replace"
    ])

    position = random.randint(1, len(word) - 2)

    if operation == "delete":
        word = word[:position] + word[position + 1:]

    elif operation == "swap":
        word = (
            word[:position]
            + word[position + 1]
            + word[position]
            + word[position + 2:]
        )

    elif operation == "replace":
        letter = random.choice(string.ascii_lowercase)
        word = word[:position] + letter + word[position + 1:]

    words[index] = word

    return " ".join(words)


def train_model():
    """
    Train the neural network using text questions
    stored in the KnowledgeItem database.
    """

    records = list(
        KnowledgeItem.objects.filter(
            question_type="text"
        ).order_by("id")
    )

    if len(records) < 2:
        return {
            "success": False,
            "message": "Add at least two text questions before training."
        }

    training_questions = []
    training_labels = []

    random.seed(42)

    for record in records:

        # Original question
        training_questions.append(record.question)
        training_labels.append(record.id)

        # Generate spelling variations
        for _ in range(100):
            variation = create_typo(record.question)

            training_questions.append(variation)
            training_labels.append(record.id)

    # Convert text into numerical features
    vectorizer = TfidfVectorizer(
        analyzer="char",
        ngram_range=(2, 5),
        lowercase=True,
        sublinear_tf=True
    )

    X = vectorizer.fit_transform(training_questions)

    y = np.array(training_labels)

    # Create the neural network
    neural_network = MLPClassifier(
        hidden_layer_sizes=(32, 16),
        activation="relu",
        solver="adam",
        max_iter=1000,
        random_state=42,
        early_stopping=False
    )

    # Train the network
    neural_network.fit(X, y)

    # Save the trained model
    joblib.dump(
        {
            "vectorizer": vectorizer,
            "neural_network": neural_network,
            "question_ids": [record.id for record in records],
            "questions": [record.question for record in records]
        },
        MODEL_PATH
    )

    return {
        "success": True,
        "message": "NeuroAnswer neural network trained successfully!",
        "questions_trained": len(records),
        "training_examples": len(training_questions)
    }


def predict_answer(user_question):
    """
    Recognize a user's question and retrieve
    the original answer from the database.
    """

    if not MODEL_PATH.exists():
        return {
            "success": False,
            "message": "The neural network has not been trained yet."
        }

    if not user_question or not user_question.strip():
        return {
            "success": False,
            "message": "Please enter a question."
        }

    saved_model = joblib.load(MODEL_PATH)

    vectorizer = saved_model["vectorizer"]
    neural_network = saved_model["neural_network"]

    question_ids = saved_model["question_ids"]
    original_questions = saved_model["questions"]

    # Convert user question into numerical features
    user_vector = vectorizer.transform([user_question])

    # Compare against original trained questions
    question_vectors = vectorizer.transform(original_questions)

    similarities = cosine_similarity(
        user_vector,
        question_vectors
    )[0]

    best_index = int(np.argmax(similarities))
    similarity_score = float(similarities[best_index])

    # Reject questions that are too different
    if similarity_score < 0.25:
        return {
            "success": False,
            "message": "Sorry, I do not recognize that question.",
            "similarity": round(similarity_score, 3)
        }

    # Ask the neural network to predict the question ID
    probabilities = neural_network.predict_proba(user_vector)[0]

    predicted_index = int(np.argmax(probabilities))
    predicted_id = int(neural_network.classes_[predicted_index])

    # If the neural network prediction is inconsistent
    # with the closest original question, use the closest one.
    closest_id = question_ids[best_index]

    if predicted_id != closest_id:
        predicted_id = closest_id

    # Retrieve the exact original answer
    record = KnowledgeItem.objects.filter(
        id=predicted_id,
        question_type="text"
    ).first()

    if record is None:
        return {
            "success": False,
            "message": "The matching answer could not be found."
        }

    return {
        "success": True,
        "question": record.question,
        "answer": record.answer,
        "similarity": round(similarity_score, 3)
    }
