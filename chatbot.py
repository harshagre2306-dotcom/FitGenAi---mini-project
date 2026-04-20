from google import genai

# API KEY
client = genai.Client(api_key="AIzaSyBQwT56g25_PbGxjIwaftDkVbBzFZ492r0")

MODEL_NAME = "gemini-2.5-flash"

def ask_chatbot(user_message, user_details=None):
    
    # Build user context
    user_context = ""
    if user_details:
        user_context = f"""
        The user has the following profile:
        - Age: {user_details.get('age', 'Not specified')}
        - Height: {user_details.get('height', 'Not specified')} cm
        - Weight: {user_details.get('weight', 'Not specified')} kg
        - Gender: {user_details.get('gender', 'Not specified')}
        - Goal: {user_details.get('goal', 'Not specified')}
        - Activity Level: {user_details.get('activity', 'Not specified')}
        - Workout Type: {user_details.get('workout_type', 'Not specified')}
        
        When giving advice, consider their specific profile and goals.
        """
    else:
        user_context = """
        The user is not logged in or has not provided their fitness details yet.
        Give general fitness advice that applies to most people.
        """

    prompt = f"""
    You are a professional fitness trainer and diet expert.
    
    {user_context}
    
    IMPORTANT FORMATTING RULES:
    1. Use clear step-by-step formatting with numbered lists (1., 2., 3.)
    2. Use bullet points (•) for sub-points
    3. Add proper line breaks between sections
    4. Use headings with **bold text** for different topics
    5. Keep paragraphs short and easy to read
    6. Add spacing between different sections
    
    Answer the user's question about:
    - gym workout
    - fat loss
    - muscle gain
    - vegetarian diet
    - fitness tips
    - nutrition advice
    - exercise form
    
    User question: {user_message}
    
    Provide a well-structured, detailed response with proper spacing.
    """

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
    )

    return response.text