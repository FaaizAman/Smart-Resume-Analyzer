import streamlit as st
import nltk
import spacy
import pandas as pd
import base64, random
import time, datetime
from pyresparser import ResumeParser
from pdfminer.layout import LAParams
from pdfminer.pdfpage import PDFPage
from pdfminer.pdfinterp import PDFResourceManager
from pdfminer.pdfinterp import PDFPageInterpreter
from pdfminer.converter import TextConverter
import io
from streamlit_tags import st_tags
from PIL import Image
import pymysql
from Courses import ds_course, web_course, android_course, ios_course, uiux_course, resume_videos, interview_videos
import pafy
import plotly.express as px
import re
import os
from dotenv import load_dotenv
# import mysql.connector

# Load environment variables
load_dotenv()

# Fetch credentials from .env
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")

# Download necessary NLTK data
nltk.download('stopwords')
try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    st.error("Please download the spaCy English model: 'python -m spacy download en_core_web_sm'")
    st.stop()

# Create upload directory if it doesn't exist
UPLOAD_DIR = './Uploaded_Resumes'
if not os.path.exists(UPLOAD_DIR):
    os.makedirs(UPLOAD_DIR)
    st.sidebar.info(f"Created upload directory at: {os.path.abspath(UPLOAD_DIR)}")


def fetch_yt_video(link):
    try:
        video = pafy.new(link)
        return video.title
    except:
        return "Video Title Unavailable"


def get_table_download_link(df, filename, text):
    csv = df.to_csv(index=False)
    b64 = base64.b64encode(csv.encode()).decode()
    href = f'<a href="data:file/csv;base64,{b64}" download="{filename}">{text}</a>'
    return href


def pdf_reader(file):
    resource_manager = PDFResourceManager()
    fake_file_handle = io.StringIO()
    converter = TextConverter(resource_manager, fake_file_handle, laparams=LAParams())
    page_interpreter = PDFPageInterpreter(resource_manager, converter)
    with open(file, 'rb') as fh:
        for page in PDFPage.get_pages(fh, caching=True, check_extractable=True):
            page_interpreter.process_page(page)
        text = fake_file_handle.getvalue()
    converter.close()
    fake_file_handle.close()
    return text


def show_pdf(file_path):
    with open(file_path, "rb") as f:
        base64_pdf = base64.b64encode(f.read()).decode('utf-8')
    pdf_display = F'<iframe src="data:application/pdf;base64,{base64_pdf}" width="100%" height="800" style="border: none;"></iframe>'
    st.markdown(pdf_display, unsafe_allow_html=True)


def course_recommender(course_list, title="**Courses & Certificates🎓 Recommendations**"):
    st.subheader(title)
    c = 0
    rec_course = []
    no_of_reco = st.slider('Choose Number of Course Recommendations:', 1, 10, 4, key=f"slider_{title}")
    random.shuffle(course_list)
    for c_name, c_link in course_list:
        c += 1
        st.markdown(f"({c}) [{c_name}]({c_link})")
        rec_course.append(c_name)
        if c == no_of_reco:
            break
    return rec_course


# Database connection function
def get_db_connection():
    try:
        connection = pymysql.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD,
            charset='utf8mb4',
            autocommit=True
        )
        return connection
    except Exception as e:
        st.error(f"Database connection error: {e}")
        return None


# Initialize database and table
def init_database():
    connection = get_db_connection()
    if connection:
        try:
            cursor = connection.cursor()

            # Create database if not exists
            db_sql = """CREATE DATABASE IF NOT EXISTS SRA CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"""
            cursor.execute(db_sql)
            cursor.execute("USE SRA")

            # Create table with updated schema - using TEXT instead of VARCHAR for large fields
            DB_table_name = 'user_data'
            table_sql = f"""CREATE TABLE IF NOT EXISTS {DB_table_name} (
                            ID INT NOT NULL AUTO_INCREMENT,
                            Name varchar(100) NOT NULL,
                            Email_ID VARCHAR(50) NOT NULL,
                            resume_score VARCHAR(8) NOT NULL,
                            Timestamp VARCHAR(50) NOT NULL,
                            Page_no VARCHAR(5) NOT NULL,
                            Predicted_Field VARCHAR(25) NOT NULL,
                            User_level VARCHAR(30) NOT NULL,
                            Actual_skills TEXT NOT NULL,
                            Recommended_skills TEXT NOT NULL,
                            Recommended_courses TEXT NOT NULL,
                            PRIMARY KEY (ID)
                        ) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"""
            cursor.execute(table_sql)

            # st.sidebar.success("Database initialized successfully")
            return True
        except Exception as e:
            st.sidebar.error(f"Database initialization error: {e}")
            return False
        finally:
            connection.close()
    return False


def insert_data(name, email, res_score, timestamp, no_of_pages, reco_field, cand_level, skills, recommended_skills,
                courses):
    connection = get_db_connection()
    if connection:
        try:
            cursor = connection.cursor()
            cursor.execute("USE SRA")

            # Convert all data to strings
            skills_str = str(skills)
            recommended_skills_str = str(recommended_skills)
            courses_str = str(courses)

            # Debug output
            st.write(f"Skills length: {len(skills_str)}")
            st.write(f"Recommended skills length: {len(recommended_skills_str)}")
            st.write(f"Courses length: {len(courses_str)}")

            DB_table_name = 'user_data'
            insert_sql = f"INSERT INTO {DB_table_name} (Name, Email_ID, resume_score, Timestamp, Page_no, Predicted_Field, User_level, Actual_skills, Recommended_skills, Recommended_courses) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"

            rec_values = (name, email, str(res_score), timestamp, str(no_of_pages), reco_field, cand_level,
                          skills_str, recommended_skills_str, courses_str)

            cursor.execute(insert_sql, rec_values)
            connection.commit()
            st.success("✅ Data saved to database successfully!")
            return True
        except Exception as e:
            st.error(f"❌ Error inserting data: {e}")
            return False
        finally:
            connection.close()
    return False


def calculate_resume_score(resume_text):
    score = 0
    feedback = []
    missing_sections = []

    # Check for essential sections with weighted scores
    sections = {
        'Contact Information': {'pattern': r'\b\d{10}\b|\b[\w\.-]+@[\w\.-]+\.\w+\b|\blinkedin\.com/\b|\bgithub\.com/\b',
                                'weight': 10},
        'Summary/Objective': {'pattern': r'summary|objective|profile', 'weight': 10},
        'Experience': {'pattern': r'experience|work history|employment', 'weight': 25},
        'Education': {'pattern': r'education|academic|qualification', 'weight': 15},
        'Skills': {'pattern': r'skills|technical skills|competencies', 'weight': 15},
        'Projects': {'pattern': r'projects|portfolio', 'weight': 15},
        'Achievements': {'pattern': r'achievements|awards|certifications', 'weight': 10}
    }

    for section, details in sections.items():
        if re.search(details['pattern'], resume_text, re.IGNORECASE):
            score += details['weight']
            feedback.append(f"✅ **{section}** found (+{details['weight']}%)")
        else:
            missing_sections.append(section)
            feedback.append(f"❌ **{section}** missing")

    # Quality checks with weighted scores
    quality_checks = {
        'Action Verbs': {
            'pattern': r'\b(led|managed|developed|created|implemented|improved|increased|reduced|optimized|saved)\b',
            'weight': 5},
        'Quantifiable Results': {'pattern': r'\b\d+%?\b|\$?\d+[KM]?\b', 'weight': 10},
        'Technical Keywords': {
            'pattern': r'\b(python|java|javascript|sql|react|node|aws|docker|kubernetes|machine learning|data analysis)\b',
            'weight': 5}
    }

    for check, details in quality_checks.items():
        matches = len(re.findall(details['pattern'], resume_text, re.IGNORECASE))
        if matches > 0:
            points = min(matches * 2, details['weight'])  # Cap the points
            score += points
            feedback.append(f"✅ **{check}**: {matches} instances found (+{points}%)")

    # Length check
    word_count = len(resume_text.split())
    if 400 <= word_count <= 800:
        score += 10
        feedback.append(f"✅ **Optimal length**: {word_count} words (+10%)")
    else:
        feedback.append(f"⚠️ **Length issue**: {word_count} words (ideal: 400-800)")

    # Penalize for missing essential sections
    essential_missing = [s for s in missing_sections if
                         s in ['Contact Information', 'Experience', 'Education', 'Skills']]
    if essential_missing:
        penalty = len(essential_missing) * 5
        score = max(0, score - penalty)
        feedback.append(f"⚠️ **Penalty**: Missing {len(essential_missing)} essential sections (-{penalty}%)")

    return min(score, 100), feedback, missing_sections


def extract_skills_from_text(resume_text, existing_skills):
    """Extract additional skills from resume text using keyword matching"""
    skill_keywords = [
        'python', 'java', 'javascript', 'sql', 'html', 'css', 'react', 'angular', 'vue',
        'node', 'express', 'django', 'flask', 'aws', 'azure', 'gcp', 'docker', 'kubernetes',
        'machine learning', 'deep learning', 'data analysis', 'tableau', 'power bi', 'excel',
        'project management', 'agile', 'scrum', 'leadership', 'communication', 'teamwork',
        'problem solving', 'analytical skills', 'creativity', 'time management', 'adaptability'
    ]

    found_skills = []
    resume_lower = resume_text.lower()

    for skill in skill_keywords:
        if skill in resume_lower and skill not in [s.lower() for s in existing_skills]:
            found_skills.append(skill.title())

    return found_skills


def analyze_skills(resume_data, resume_text):
    skill_categories = {
        'Data Science': ['tensorflow', 'keras', 'pytorch', 'machine learning', 'deep learning', 'flask', 'streamlit',
                         'data science', 'nlp', 'computer vision', 'statistics', 'algorithm', 'python', 'r ', 'sql',
                         'tableau', 'power bi', 'data analysis', 'pandas', 'numpy'],
        'Web Development': ['react', 'django', 'node', 'express', 'php', 'laravel', 'magento', 'wordpress',
                            'javascript', 'angular', 'vue', 'c#', 'flask', 'html', 'css', 'bootstrap', 'rest api',
                            'mongodb', 'mysql', 'postgresql'],
        'Android Development': ['android', 'kotlin', 'java', 'flutter', 'xml', 'kivy', 'mobile', 'ios', 'swift',
                                'react native', 'xd', 'ui design', 'firebase'],
        'UI/UX Design': ['ux', 'ui', 'adobe xd', 'figma', 'zeplin', 'balsamiq', 'prototyping', 'wireframes',
                         'adobe photoshop', 'illustrator', 'after effects', 'premier pro', 'indesign',
                         'user research', 'user experience', 'design thinking', 'interaction design']
    }

    course_mapping = {
        'Data Science': ds_course,
        'Web Development': web_course,
        'Android Development': android_course,
        'UI/UX Design': uiux_course
    }

    # Get skills from parser and extract additional ones from text
    base_skills = resume_data.get('skills', [])
    additional_skills = extract_skills_from_text(resume_text, base_skills)
    all_skills = base_skills + additional_skills

    best_match = None
    max_matches = 0
    user_skills = [skill.lower() for skill in all_skills]

    for field, keywords in skill_categories.items():
        matches = sum(1 for keyword in keywords if any(keyword in skill for skill in user_skills))
        if matches > max_matches:
            max_matches = matches
            best_match = field

    if best_match is None or max_matches < 2:
        best_match = 'Data Science'

    recommended_skills = {
        'Data Science': ['Data Visualization', 'Predictive Analysis', 'Statistical Modeling', 'Data Mining',
                         'Machine Learning', 'Deep Learning', 'Natural Language Processing', 'Computer Vision',
                         'Python Programming', 'R Programming', 'SQL Databases', 'Big Data Technologies',
                         'Cloud Platforms (AWS/Azure/GCP)', 'Docker & Kubernetes', 'CI/CD Pipelines'],
        'Web Development': ['Frontend Frameworks (React/Vue/Angular)', 'Backend Development', 'RESTful APIs',
                            'Database Management', 'Authentication & Authorization', 'Testing (Jest/JUnit)',
                            'DevOps Practices', 'Cloud Deployment', 'Performance Optimization',
                            'Security Best Practices'],
        'Android Development': ['Kotlin/Java', 'Android SDK', 'Material Design', 'RESTful APIs', 'Database Management',
                                'Firebase Services', 'Testing (JUnit/Espresso)', 'Performance Optimization',
                                'Security Best Practices', 'CI/CD for Mobile'],
        'UI/UX Design': ['User Research', 'Wireframing & Prototyping', 'Visual Design', 'Interaction Design',
                         'Design Systems', 'Usability Testing', 'Accessibility', 'Design Thinking',
                         'Tools Proficiency (Figma/XD/Sketch)', 'Frontend Development Basics']
    }

    return best_match, recommended_skills[best_match], course_mapping.get(best_match, ds_course), all_skills


def run():
    st.set_page_config(
        page_title="Smart Resume Analyzer",
        page_icon='./Logo/SRA_logo1.png',
        layout="wide",
        initial_sidebar_state="expanded"
    )

    # Custom CSS
    st.markdown("""
    <style>
    .main-header {
        font-size: 3rem;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .score-card {
        background-color: #f0f2f6;
        padding: 20px;
        border-radius: 10px;
        margin: 10px 0;
    }
    .recommendation-box {
        background-color: #e6f7ff;
        padding: 15px;
        border-radius: 10px;
        margin: 10px 0;
        border-left: 4px solid #1890ff;
    }
    .login-container {
        background-color: #f8f9fa;
        padding: 30px;
        border-radius: 10px;
        border: 1px solid #dee2e6;
        margin: 20px auto;
        max-width: 500px;
    }
    .upload-container {
        text-align: center;
        margin: 30px auto;
        max-width: 600px;
    }
    </style>
    """, unsafe_allow_html=True)

    st.markdown('<h1 class="main-header">📄 Smart Resume Analyzer</h1>', unsafe_allow_html=True)

    # Display upload directory info in sidebar
    # st.sidebar.info(f"Resumes are saved to:\n`{os.path.abspath(UPLOAD_DIR)}`")

    # Initialize database on app start
    if 'db_initialized' not in st.session_state:
        if init_database():
            st.session_state.db_initialized = True

    # Sidebar
    with st.sidebar:
        try:
            img = Image.open('./Logo/SRA_logo2.png')
            img = img.resize((150, 150))
            st.image(img)
        except:
            st.info("Logo image not found")

        st.title("Navigation")
        activities = ["Analyze Resume", "Admin Dashboard"]
        choice = st.radio("Choose an option:", activities)

        st.markdown("---")
        st.info("""
        **How it works:**
        1. Upload your resume (PDF)
        2. Get instant analysis
        3. Receive personalized recommendations
        4. Improve your resume score
        """)

    if choice == "Analyze Resume":
        # Centered upload section
        st.markdown('<div class="upload-container">', unsafe_allow_html=True)
        st.header("📤 Upload Your Resume")
        pdf_file = st.file_uploader("Choose your Resume (PDF format)", type=["pdf"],
                                    help="Upload a PDF resume for analysis", label_visibility="collapsed")
        st.markdown('</div>', unsafe_allow_html=True)

        if pdf_file is not None:
            # Save uploaded file with proper path handling
            save_image_path = os.path.join(UPLOAD_DIR, pdf_file.name)
            with open(save_image_path, "wb") as f:
                f.write(pdf_file.getbuffer())

            # Show success message with file path
            st.success(f"✅ Resume saved to: `{os.path.abspath(save_image_path)}`")

            # Create tabs for better organization
            tab1, tab2, tab3 = st.tabs(["📄 Resume Preview", "📊 Analysis Results", "🎯 Recommendations"])

            with tab1:
                st.subheader("Resume Preview")
                show_pdf(save_image_path)

            with tab2:
                try:
                    with st.spinner("Analyzing your resume..."):
                        resume_data = ResumeParser(save_image_path).get_extracted_data()

                    if resume_data:
                        resume_text = pdf_reader(save_image_path)

                        st.subheader("👤 Basic Information")
                        info_col1, info_col2 = st.columns(2)

                        with info_col1:
                            st.info(f"**Name:** {resume_data.get('name', 'Not found')}")
                            st.info(f"**Email:** {resume_data.get('email', 'Not found')}")

                        with info_col2:
                            st.info(f"**Contact:** {resume_data.get('mobile_number', 'Not found')}")
                            st.info(f"**Pages:** {resume_data.get('no_of_pages', 'Not found')}")

                        # Experience level
                        pages = resume_data.get('no_of_pages', 1)
                        if pages == 1:
                            cand_level = "Fresher"
                            level_emoji = "🎓"
                        elif pages == 2:
                            cand_level = "Intermediate"
                            level_emoji = "💼"
                        else:
                            cand_level = "Experienced"
                            level_emoji = "👨‍💼"

                        st.success(f"**Experience Level:** {level_emoji} {cand_level}")

                        # Skills analysis with enhanced extraction
                        st.subheader("🔧 Skills Analysis")
                        reco_field, recommended_skills, recommended_courses, all_skills = analyze_skills(resume_data,
                                                                                                         resume_text)

                        st.markdown(
                            f'<div class="recommendation-box"><h4>🎯 Predicted Career Field: {reco_field}</h4></div>',
                            unsafe_allow_html=True)

                        # Current skills with better display
                        if all_skills:
                            st.subheader("Your Current Skills")
                            # Display skills in a compact format
                            cols = st.columns(3)
                            for i, skill in enumerate(all_skills):
                                with cols[i % 3]:
                                    st.success(f"• {skill}")
                        else:
                            st.warning("No skills detected in your resume")

                        # Resume score calculation
                        st.subheader("📈 Resume Score Analysis")
                        resume_score, feedback, missing_sections = calculate_resume_score(resume_text)

                        # Display score card
                        st.markdown(f'<div class="score-card"><h3>Overall Score: {resume_score}%</h3></div>',
                                    unsafe_allow_html=True)

                        # Progress bar
                        progress_color = "red" if resume_score < 50 else "orange" if resume_score < 70 else "green"
                        st.markdown(f"""
                        <style>
                            .stProgress > div > div > div > div {{
                                background-color: {progress_color};
                            }}
                        </style>
                        """, unsafe_allow_html=True)

                        st.progress(resume_score / 100)

                        # Feedback
                        with st.expander("📋 Detailed Feedback", expanded=True):
                            for item in feedback:
                                if '✅' in item:
                                    st.success(item)
                                elif '❌' in item:
                                    st.error(item)
                                elif '⚠️' in item:
                                    st.warning(item)
                                else:
                                    st.info(item)

                        # Score interpretation
                        if resume_score < 50:
                            st.error(
                                "**Your resume needs significant improvement. Focus on adding missing sections and using action-oriented language.**")
                        elif resume_score < 70:
                            st.warning("**Your resume is decent but could be improved. Review the suggestions above.**")
                        elif resume_score < 85:
                            st.info("**Good resume! With a few tweaks, it could be excellent.**")
                        else:
                            st.success("**Excellent resume! You're well-prepared for job applications.**")

                        # Save to database button
                        if st.button("💾 Save Analysis to Database", type="primary"):
                            ts = time.time()
                            cur_date = datetime.datetime.fromtimestamp(ts).strftime('%Y-%m-%d')
                            cur_time = datetime.datetime.fromtimestamp(ts).strftime('%H:%M:%S')
                            timestamp = str(cur_date + '_' + cur_time)

                            success = insert_data(
                                resume_data.get('name', 'Unknown'),
                                resume_data.get('email', 'unknown@example.com'),
                                str(resume_score),
                                timestamp,
                                str(pages),
                                reco_field,
                                cand_level,
                                all_skills,
                                recommended_skills,
                                recommended_courses
                            )

                    else:
                        st.error("Could not extract data from your resume. Please try a different PDF format.")

                except Exception as e:
                    st.error(f"Error processing resume: {str(e)}")

            with tab3:
                if resume_data:
                    st.subheader("🚀 Career Recommendations")

                    # Recommended skills
                    st.markdown('<div class="recommendation-box"><h4>🛠️ Recommended Skills to Add</h4></div>',
                                unsafe_allow_html=True)

                    # Display recommended skills in a better format
                    rec_cols = st.columns(2)
                    for i, skill in enumerate(recommended_skills):
                        with rec_cols[i % 2]:
                            st.info(f"📌 {skill}")

                    # Course recommendations
                    rec_course = course_recommender(recommended_courses, "🎓 Recommended Courses")

                    # Bonus content
                    st.subheader("🎥 Learning Resources")

                    col1, col2 = st.columns(2)

                    with col1:
                        with st.expander("📝 Resume Writing Tips", expanded=True):
                            resume_vid = random.choice(resume_videos)
                            res_vid_title = fetch_yt_video(resume_vid)
                            st.video(resume_vid)
                            st.caption(res_vid_title)

                    with col2:
                        with st.expander("💼 Interview Preparation", expanded=True):
                            interview_vid = random.choice(interview_videos)
                            int_vid_title = fetch_yt_video(interview_vid)
                            st.video(interview_vid)
                            st.caption(int_vid_title)

    else:  # Admin Dashboard
        # Centered login form like the upload section
        st.markdown('<div class="login-container">', unsafe_allow_html=True)
        st.header("🔧 Admin Login")

        # Login form
        with st.form("admin_login_form"):
            ad_user = st.text_input("Username", placeholder="Enter admin username")
            ad_password = st.text_input("Password", type='password', placeholder="Enter admin password")
            login_btn = st.form_submit_button("Login")

        st.markdown('</div>', unsafe_allow_html=True)

        if login_btn:
            if ad_user == 'admin' and ad_password == 'admin123':
                st.success("Welcome Admin! 👋")

                # Add refresh button
                col1, col2 = st.columns([3, 1])
                with col2:
                    if st.button("🔄 Refresh Data"):
                        st.experimental_rerun()

                # Display user data
                connection = get_db_connection()
                if connection:
                    try:
                        cursor = connection.cursor()
                        cursor.execute("USE SRA")
                        cursor.execute('''SELECT * FROM user_data ORDER BY Timestamp DESC''')
                        data = cursor.fetchall()

                        if data:
                            st.subheader("📊 User Analytics")

                            df = pd.DataFrame(data,
                                              columns=['ID', 'Name', 'Email', 'Resume Score', 'Timestamp', 'Total Page',
                                                       'Predicted Field', 'User Level', 'Actual Skills',
                                                       'Recommended Skills',
                                                       'Recommended Course'])

                            # Show latest entries first
                            st.info(f"Total Records: {len(df)}")

                            # Metrics
                            col1, col2, col3, col4 = st.columns(4)
                            with col1:
                                st.metric("Total Users", len(df))
                            with col2:
                                avg_score = df['Resume Score'].astype(float).mean()
                                st.metric("Average Score", f"{avg_score:.1f}%")
                            with col3:
                                top_field = df['Predicted Field'].mode()[0] if len(df) > 0 else "N/A"
                                st.metric("Top Field", top_field)
                            with col4:
                                latest_date = df['Timestamp'].iloc[0].split('_')[0] if len(df) > 0 else "N/A"
                                st.metric("Latest Entry", latest_date)

                            # Search and filter functionality
                            st.subheader("🔍 Data Explorer")
                            search_term = st.text_input("Search by name, email, or skills:", "")

                            if search_term:
                                filtered_df = df[
                                    df.apply(lambda row: row.astype(str).str.contains(search_term, case=False).any(),
                                             axis=1)]
                                st.info(f"Found {len(filtered_df)} matching records")
                                display_df = filtered_df
                            else:
                                display_df = df

                            # Data table with improved formatting
                            st.dataframe(
                                display_df,
                                use_container_width=True,
                                height=400
                            )

                            # Download option
                            st.markdown(get_table_download_link(display_df, 'User_Data.csv', '📥 Download Report'),
                                        unsafe_allow_html=True)

                            # Analytics charts
                            st.subheader("📈 Analytics Dashboard")

                            tab1, tab2, tab3, tab4 = st.tabs(
                                ["Field Distribution", "Score Analysis", "Experience Levels", "Recent Activity"])

                            with tab1:
                                field_df = df['Predicted Field'].value_counts().reset_index()
                                field_df.columns = ['Field', 'Count']
                                fig = px.pie(field_df, values='Count', names='Field',
                                             title='Career Field Distribution', hole=0.4)
                                st.plotly_chart(fig, use_container_width=True)

                            with tab2:
                                fig = px.histogram(df, x='Resume Score',
                                                   title='Resume Score Distribution',
                                                   labels={'Resume Score': 'Score (%)'},
                                                   nbins=20)
                                fig.update_layout(bargap=0.1)
                                st.plotly_chart(fig, use_container_width=True)

                                # Score statistics
                                score_stats = df['Resume Score'].astype(float).describe()
                                st.write("**Score Statistics:**")
                                st.json({
                                    "Mean": f"{score_stats['mean']:.1f}%",
                                    "Median": f"{df['Resume Score'].astype(float).median():.1f}%",
                                    "Minimum": f"{score_stats['min']:.1f}%",
                                    "Maximum": f"{score_stats['max']:.1f}%"
                                })

                            with tab3:
                                level_df = df['User Level'].value_counts().reset_index()
                                level_df.columns = ['Level', 'Count']
                                fig = px.bar(level_df, x='Level', y='Count',
                                             title='User Experience Levels',
                                             color='Level')
                                st.plotly_chart(fig, use_container_width=True)

                            with tab4:
                                # Show recent activity (last 10 entries)
                                recent_df = df.head(10).copy()
                                recent_df['Date'] = recent_df['Timestamp'].apply(lambda x: x.split('_')[0])
                                recent_df['Time'] = recent_df['Timestamp'].apply(lambda x: x.split('_')[1])

                                st.dataframe(
                                    recent_df[['Name', 'Email', 'Resume Score', 'Predicted Field', 'Date', 'Time']],
                                    use_container_width=True
                                )

                                # Activity timeline
                                timeline_df = df.copy()
                                timeline_df['Date'] = timeline_df['Timestamp'].apply(lambda x: x.split('_')[0])
                                daily_activity = timeline_df['Date'].value_counts().sort_index().reset_index()
                                daily_activity.columns = ['Date', 'Count']

                                fig = px.line(daily_activity, x='Date', y='Count',
                                              title='Daily User Activity',
                                              markers=True)
                                st.plotly_chart(fig, use_container_width=True)

                        else:
                            st.info("No user data available yet. Upload some resumes to see data here.")

                    except Exception as e:
                        st.error(f"Database error: {e}")
                        st.info("Make sure you have uploaded resumes and they were successfully processed.")
                    finally:
                        connection.close()

            else:
                st.error("❌ Invalid admin credentials")


if __name__ == "__main__":
    run()