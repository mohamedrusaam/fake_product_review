# nltk.download('wordnet')
# nltk.download('omw-1.4')


import streamlit as st
import pickle
import matplotlib.pyplot as plt
import pandas as pd
import re
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
import os
import requests
from scraper.amazon_scraper import get_amazon_reviews
from scraper.flipkart_scraper import get_flipkart_reviews
from scraper.youtube_scraper import get_youtube_comments, get_video_id_from_url
import nltk

# make sure wordnet is available
nltk.download('wordnet')
nltk.download('omw-1.4')  # often required together

# Check for and load the model and vectorizer
try:
    with open('model/model.pkl', 'rb') as f:
        model = pickle.load(f)
    with open('model/tfidf.pkl', 'rb') as f:
        tfidf_vectorizer = pickle.load(f)
except FileNotFoundError:
    st.error("Model files not found! Please run `python train.py` first.")
    st.stop()

# Ensure necessary NLTK data is downloaded for preprocessing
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
    text = text.lower()
    text = re.sub(r'[^a-z\s]', '', text)
    stop_words = set(stopwords.words('english'))
    words = text.split()
    filtered_words = [word for word in words if word not in stop_words]
    lemmatizer = WordNetLemmatizer()
    lemmatized_words = [lemmatizer.lemmatize(word) for word in filtered_words]
    return ' '.join(lemmatized_words)

def predict_review(review):
    """
    Predicts if a single review is fake or real and returns confidence.
    """
    processed_review = preprocess_text(review)
    review_tfidf = tfidf_vectorizer.transform([processed_review])
    prediction = model.predict(review_tfidf)[0]
    confidence = model.predict_proba(review_tfidf)[0][prediction]
    return "Real" if prediction == 1 else "Fake", confidence

def get_final_url(url):
    """
    Follows a shortened URL to its final destination URL.
    This is useful for handling amzn.in or fkrt.it links.
    """
    try:
        response = requests.head(url, allow_redirects=True, timeout=10)
        return response.url
    except requests.RequestException:
        return url

def identify_platform(url):
    """
    Identifies the platform from URL with better pattern matching.
    """
    final_url = get_final_url(url)
    
    # Amazon patterns (including amzn.in, amazon.com, amazon.in)
    amazon_patterns = [
        r'amazon\.com',
        r'amazon\.in',
        r'amzn\.in',
        r'amzn\.to',
        r'amazon\.',
    ]
    
    # Flipkart patterns (including fkrt.it)
    flipkart_patterns = [
        r'flipkart\.com',
        r'fkrt\.it',
        r'dl\.flipkart\.com'
    ]
    
    # YouTube patterns
    youtube_patterns = [
        r'youtube\.com',
        r'youtu\.be',
        r'm\.youtube\.com'
    ]
    
    for pattern in amazon_patterns:
        if re.search(pattern, final_url, re.IGNORECASE):
            return 'amazon'
    
    for pattern in flipkart_patterns:
        if re.search(pattern, final_url, re.IGNORECASE):
            return 'flipkart'
    
    for pattern in youtube_patterns:
        if re.search(pattern, final_url, re.IGNORECASE):
            return 'youtube'
    
    return None

def get_reviews_from_url(url):
    """
    Determines the platform from the URL and scrapes reviews.
    """
    platform = identify_platform(url)
    
    if platform == 'amazon':
        return get_amazon_reviews(url)
    elif platform == 'flipkart':
        return get_flipkart_reviews(url)
    elif platform == 'youtube':
        youtube_api_key = st.secrets["youtube_api_key"]
        video_id = get_video_id_from_url(url)
        if video_id:
            return get_youtube_comments(video_id, api_key=youtube_api_key)
        else:
            return None
    else:
        return None

def display_analysis_results(reviews_list, user_input):
    """
    Displays the analysis results for batch review processing.
    """
    if not reviews_list:
        st.warning("No reviews found for this URL.")
        return

    # Batch prediction
    st.subheader("📊 Batch Analysis Results")
    
    with st.spinner("Analyzing reviews..."):
        processed_reviews = [preprocess_text(review) for review in reviews_list]
        reviews_tfidf = tfidf_vectorizer.transform(processed_reviews)
        predictions = model.predict(reviews_tfidf)
        probabilities = model.predict_proba(reviews_tfidf)
    
    real_count = int(sum(predictions == 1))
    fake_count = int(sum(predictions == 0))
    total_reviews = len(reviews_list)
    
    # Display summary metrics
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric(label="📝 Total Reviews", value=total_reviews)
    with col2:
        st.metric(label="✅ Real Reviews", value=f"{real_count} ({round(real_count/total_reviews*100)}%)")
    with col3:
        st.metric(label="❌ Fake Reviews", value=f"{fake_count} ({round(fake_count/total_reviews*100)}%)")

    # Pie chart visualization
    if real_count > 0 or fake_count > 0:
        fig, ax = plt.subplots(figsize=(8, 6))
        labels = ['Real Reviews', 'Fake Reviews']
        sizes = [real_count, fake_count]
        colors = ['#4CAF50', '#F44336']
        
        wedges, texts, autotexts = ax.pie(sizes, labels=labels, autopct='%1.1f%%', 
                                         startangle=90, colors=colors, textprops={'fontsize': 12})
        ax.set_title('Review Classification Distribution', fontsize=14, fontweight='bold')
        
        st.pyplot(fig)

    # Detailed results table
    st.subheader("🔍 Detailed Analysis")
    
    results_data = []
    for i, (review, prediction, prob) in enumerate(zip(reviews_list, predictions, probabilities)):
        label = "Real ✅" if prediction == 1 else "Fake ❌"
        confidence = prob[prediction] * 100
        results_data.append({
            'Review #': i + 1,
            'Review Text': review[:100] + "..." if len(review) > 100 else review,
            'Classification': label,
            'Confidence': f"{confidence:.1f}%"
        })
    
    results_df = pd.DataFrame(results_data)
    
    # Display with styling
    st.dataframe(
        results_df.head(10), 
        use_container_width=True,
        hide_index=True
    )
    
    if len(results_df) > 10:
        st.info(f"Showing top 10 results. Total {len(results_df)} reviews analyzed.")
    
    # Risk assessment
    fake_percentage = (fake_count / total_reviews) * 100
    st.subheader("🎯 Risk Assessment")
    
    if fake_percentage < 10:
        st.success("✅ **Low Risk**: Very few fake reviews detected. This appears to be a reliable source.")
    elif fake_percentage < 25:
        st.warning("⚠️ **Medium Risk**: Some fake reviews detected. Exercise caution when reading reviews.")
    elif fake_percentage < 50:
        st.error("🚨 **High Risk**: Significant number of fake reviews detected. Be very careful when making decisions.")
    else:
        st.error("🚨 **Very High Risk**: Majority of reviews appear to be fake. Consider this when making purchase decisions.")

def main():
    """
    Main function to create the Streamlit UI and handle logic.
    """
    st.set_page_config(
        page_title="Fake Review Detector", 
        layout="wide",
        page_icon="🤖"
    )
    
    st.title("✤ AI-Powered Fake Review Detector")
    
    # Add description and instructions
    st.markdown("""
    **Detect fake reviews instantly!** This tool uses advanced machine learning to analyze reviews and identify potentially fake content.
    
    📋 **How to use:**
    - **Single Review**: Paste any review text to check if it's genuine
    - **Bulk Analysis**: Enter a product URL from Amazon, Flipkart, or YouTube to analyze all reviews
    
    🔗 **Supported URLs:**
    - Amazon: amazon.com, amazon.in, amzn.in links
    - Flipkart: flipkart.com, fkrt.it links  
    - YouTube: youtube.com, youtu.be video links
    """)
    
    st.markdown("---")

    # Main input section
    st.subheader("📝 Enter Review or URL")
    user_input = st.text_area(
        "Paste a review text or product/video URL here:",
        height=120,
        placeholder="Example: 'This product is amazing!' or 'https://www.amazon.in/dp/XXXXXXXXXX'"
    )
    
    # Analysis button with better styling
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        analyze_button = st.button("🔍 Analyze Reviews", type="primary", use_container_width=True)
    
    if analyze_button:
        if not user_input:
            st.warning("⚠️ Please enter a review or a URL to analyze.")
            return

        # Check if the input is a URL
        if user_input.startswith("http"):
            with st.spinner("🔄 Fetching and analyzing reviews... This may take a moment."):
                try:
                    # Identify platform
                    platform = identify_platform(user_input)
                    
                    if platform:
                        st.info(f"📱 Detected {platform.title()} link. Fetching reviews...")
                    
                    # Fetch reviews from the URL
                    reviews_list = get_reviews_from_url(user_input)

                    if reviews_list is None:
                        st.error("❌ Unsupported URL. Please enter a valid Amazon, Flipkart, or YouTube link.")
                        st.info("💡 **Tip**: Make sure your URL is complete and accessible.")
                        return
                    
                    display_analysis_results(reviews_list, user_input)

                except Exception as e:
                    st.error(f"❌ An error occurred while processing: {str(e)}")
                    st.info("""
                    **Troubleshooting Tips:**
                    - Ensure the URL is accessible and public
                    - Check your internet connection
                    - Try copying the URL directly from the browser address bar
                    - For Amazon: Use the product page URL (not search results)
                    - For Flipkart: Use the main product page URL
                    """)
                    
        else:
            # Single review prediction
            st.subheader("🔍 Single Review Analysis")
            
            with st.spinner("Analyzing review..."):
                prediction, confidence = predict_review(user_input)
            
            # Display results with better formatting
            col1, col2 = st.columns(2)
            
            with col1:
                if prediction == "Real":
                    st.success("✅ **REAL REVIEW**")
                    st.markdown("This review appears to be **genuine** and written by a real user.")
                else:
                    st.error("❌ **FAKE REVIEW**")
                    st.markdown("This review appears to be **fake** or artificially generated.")
            
            with col2:
                # Confidence visualization
                confidence_percent = confidence * 100
                st.metric("🎯 Confidence Level", f"{confidence_percent:.1f}%")
                
                # Add confidence interpretation
                if confidence_percent >= 90:
                    st.success("Very High Confidence")
                elif confidence_percent >= 75:
                    st.info("High Confidence")
                elif confidence_percent >= 60:
                    st.warning("Medium Confidence")
                else:
                    st.error("Low Confidence")
            
            # Display the original review
            st.subheader("📄 Analyzed Review")
            st.text_area("Original Review:", value=user_input, height=100, disabled=True)
            
            # Additional insights
            st.subheader("💡 Analysis Insights")
            review_length = len(user_input.split())
            
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Word Count", review_length)
            with col2:
                sentiment = "Positive" if any(word in user_input.lower() for word in ['good', 'great', 'excellent', 'amazing', 'love']) else "Negative" if any(word in user_input.lower() for word in ['bad', 'terrible', 'awful', 'hate', 'worst']) else "Neutral"
                st.metric("Sentiment", sentiment)
            with col3:
                complexity = "High" if review_length > 20 else "Medium" if review_length > 10 else "Low"
                st.metric("Complexity", complexity)

    # Sidebar with additional information
    with st.sidebar:
        st.header("ℹ️ About This Tool")
        st.markdown("""
        This AI model was trained on thousands of reviews to identify patterns commonly found in fake reviews.
        
        **What it detects:**
        - Unusual language patterns
        - Generic or template-like content
        - Suspicious review characteristics
        - Artificial sentiment patterns
        
        **Accuracy Note:**
        This tool provides guidance but should not be the only factor in decision-making. Always use your judgment when evaluating reviews.
        """)
        
        st.header("🔧 Technical Details")
        st.markdown("""
        - **Model**: Machine Learning Classifier
        - **Features**: TF-IDF Vectorization
        - **Preprocessing**: NLTK for text cleaning
        - **Platforms**: Amazon, Flipkart, YouTube
        """)
        
        st.header("📞 Need Help?")
        st.markdown("""
        **Common Issues:**
        - URL not working? Try copying from browser address bar
        - No reviews found? Check if the product has public reviews
        - Slow loading? Large review sets take time to process
        """)

if __name__ == "__main__":

    main()
