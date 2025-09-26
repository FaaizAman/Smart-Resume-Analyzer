# 📄 Smart Resume Analyzer

Smart Resume Analyzer is a **Streamlit-based web application** that analyzes resumes (PDF), provides a **resume score**, and recommends **skills, courses, and career paths**. It also includes an **admin dashboard** for managing and visualizing user data.

---

## 🚀 Features

- 📤 Upload resumes in PDF format.  
- 📊 Get instant **resume analysis & scoring**.  
- 🎯 Personalized **career field prediction**.  
- 🛠️ Recommended **skills and courses**.  
- 🎥 Resume & interview preparation resources.  
- 📈 **Admin dashboard** with analytics & data visualization.  
- 💾 MySQL database integration for saving user data.  

---

## ⚙️ Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/FaaizAman/Smart-Resume-Analyzer.git
   cd Smart-Resume-Analyzer
Create and activate a virtual environment

python -m venv venv
# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate


# Install dependencies

pip install -r requirements.txt


Set up environment variables

Create a .env file in the project root:

DB_HOST=localhost
DB_USER=your_username
DB_PASSWORD=your_password
DB_NAME=SRA


# Run the application with:

streamlit run App.py


📊 Admin Dashboard

Login with:

Username: admin

Password: admin123

**🛠️ Technologies Used**

Python (Streamlit, Pandas, NLTK, spaCy, PyMySQL)

MySQL (Database for user data)

Plotly (Interactive charts)

PDFMiner & PyResparser (Resume parsing)
