import os
import re
import pickle
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer

# Ensure necessary NLTK data is downloaded
try:
    stopwords.words('english')
except LookupError:
    import nltk
    nltk.download('stopwords')

try:
    WordNetLemmatizer()
except LookupError:
    import nltk
    nltk.download('wordnet')

def preprocess_text(text):
    """
    Cleans and preprocesses a single string of text.
    """
    # Convert to lowercase
    text = text.lower()
    # Remove special characters, numbers, and punctuation
    text = re.sub(r'[^a-z\s]', '', text)
    # Remove stopwords
    stop_words = set(stopwords.words('english'))
    words = text.split()
    filtered_words = [word for word in words if word not in stop_words]
    # Lemmatization
    lemmatizer = WordNetLemmatizer()
    lemmatized_words = [lemmatizer.lemmatize(word) for word in filtered_words]
    return ' '.join(lemmatized_words)

def create_and_train_model():
    """
    Creates a dummy dataset, preprocesses it, and trains a Logistic Regression model.
    Saves the trained model and TF-IDF vectorizer using pickle.
    """
    print("Creating a simulated dataset for training...")
    # Simulate a small dataset of reviews
    data = {
        'review': [
            "This product is amazing I love it so much great quality",
            "Worst product ever do not buy it waste of money",
            "Very good earbuds for the price battery lasts 6 hours",
            "This seller is a scam fake reviews everywhere",
            "Okay but the charging case is a bit flimsy",
            "Absolutely horrible experience it broke after two days",
            "Fantastic product, exactly what I expected, highly recommend",
            "The customer service is terrible and they won't issue a refund",
            "Amazing amazing amazing product, fast delivery and great quality",
            "Just received, packaged well, seems to be working as described"
        ],
        'label': [1, 0, 1, 0, 1, 0, 1, 0, 0, 1] # 1 for real, 0 for fake
    }
    df = pd.DataFrame(data)

    print("Preprocessing text...")
    df['processed_review'] = df['review'].apply(preprocess_text)

    X = df['processed_review']
    y = df['label']

    # Split data into training and testing sets
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    print("Converting text to TF-IDF features...")
    # Initialize TF-IDF Vectorizer
    tfidf_vectorizer = TfidfVectorizer(max_features=5000) # Keep it lightweight
    X_train_tfidf = tfidf_vectorizer.fit_transform(X_train)
    X_test_tfidf = tfidf_vectorizer.transform(X_test)

    print("Training Logistic Regression model...")
    # Initialize and train Logistic Regression model
    model = LogisticRegression(max_iter=1000)
    model.fit(X_train_tfidf, y_train)

    print("Model training complete.")

    # Create directories if they don't exist
    os.makedirs('model', exist_ok=True)
    os.makedirs('data', exist_ok=True)

    # Save the TF-IDF vectorizer and the model
    print("Saving the TF-IDF vectorizer and model...")
    with open('model/tfidf.pkl', 'wb') as f:
        pickle.dump(tfidf_vectorizer, f)

    with open('model/model.pkl', 'wb') as f:
        pickle.dump(model, f)

    print("Models saved successfully to the 'model/' directory.")
    print("Training process finished.")

if __name__ == "__main__":
    create_and_train_model()
