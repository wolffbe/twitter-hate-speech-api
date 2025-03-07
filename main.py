import logging
from flask import Flask, request, jsonify
from transformers import AutoModelForSequenceClassification, AutoTokenizer
import torch
import emoji
import re
import contractions
import nltk
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Download necessary NLTK data
nltk.download('stopwords')
nltk.download('wordnet')

# Initialize NLP tools
stop_words = set(stopwords.words('english'))
lemmatizer = WordNetLemmatizer()

# Load model and tokenizer
MODEL_NAME = "cardiffnlp/twitter-roberta-base-hate-latest"
logger.info(f"Loading model: {MODEL_NAME}")
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
model = AutoModelForSequenceClassification.from_pretrained(MODEL_NAME)

# Initialize Flask app
app = Flask(__name__)

# Log when the container is ready
logger.info("Serving Hate Speech Detection on Twitter API...")

# Function to preprocess tweets
def preprocess_tweet(text):
    if not isinstance(text, str):
        return ""

    text = text.lower()
    text = contractions.fix(text)
    text = re.sub(r"http\S+|www\S+", "", text)
    text = re.sub(r"@\w+|#\w+", "", text)
    text = re.sub(r"\d+", "", text)
    text = re.sub(r"[^\w\s]", "", text)
    text = emoji.demojize(text)
    
    words = text.split()
    words = [word for word in words if word not in stop_words]
    words = [lemmatizer.lemmatize(word) for word in words]
    words = [re.sub(r"(.)\1+", r"\1\1", word) for word in words]

    logger.info(f"Preprocessed tweet: {words}")

    return " ".join(words)

@app.route("/detect", methods=["POST"])
def detect():
    data = request.get_json()
    
    if "tweet" not in data:
        return jsonify({"error": "Missing 'tweet' key in request"}), 400

    logger.info(f"Received tweet for detection: {data['tweet']}")
    
    cleaned_tweet = preprocess_tweet(data["tweet"])
    
    # Tokenize and truncate to 512 tokens
    inputs = tokenizer(cleaned_tweet, return_tensors="pt", truncation=True, max_length=512)

    with torch.no_grad():
        outputs = model(**inputs)
        detection = torch.argmax(outputs.logits, dim=-1).item()

    logger.info(f"Detection result: {detection} (0 = non-hate, 1 = hate)")

    return jsonify({"hate_speech": detection})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)