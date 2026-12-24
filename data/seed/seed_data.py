"""Seed data generator for demo and offline evaluation."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from ats.database import init_db, async_session
from ats.models.db import User, Job, Resume
from ats.security.auth import hash_password


SEED_JOBS = [
    {
        "title": "Senior Python Developer",
        "department": "Engineering",
        "description": (
            "We are looking for a Senior Python Developer to join our backend team. "
            "You will design and build scalable APIs, work with databases, and mentor junior engineers. "
            "The ideal candidate has strong experience with Python, FastAPI or Django, SQL databases, "
            "and cloud infrastructure (AWS or GCP)."
        ),
        "requirements": [
            "5+ years of Python development",
            "Experience with FastAPI, Django, or Flask",
            "Strong SQL and database design skills",
            "Experience with REST API design",
            "Git version control proficiency",
            "Understanding of CI/CD pipelines",
            "Cloud infrastructure experience (AWS/GCP/Azure)",
            "Strong problem-solving skills",
        ],
        "must_haves": [
            "5+ years Python experience",
            "REST API development experience",
            "SQL database proficiency",
        ],
        "nice_to_haves": [
            "Experience with Kubernetes/Docker",
            "Machine learning exposure",
            "Open source contributions",
        ],
        "location": "Remote",
        "salary_range": "$130,000 - $170,000",
    },
    {
        "title": "Machine Learning Engineer",
        "department": "Data Science",
        "description": (
            "Join our ML team to build production machine learning systems. "
            "You will develop NLP models, build data pipelines, and deploy models at scale. "
            "Experience with PyTorch or TensorFlow, NLP, and MLOps is essential."
        ),
        "requirements": [
            "3+ years ML engineering experience",
            "Proficiency in Python and PyTorch/TensorFlow",
            "NLP experience (transformers, embeddings, text classification)",
            "Data pipeline development (Airflow, Spark)",
            "Model deployment and monitoring",
            "Strong mathematics and statistics background",
            "Experience with experiment tracking (MLflow, W&B)",
        ],
        "must_haves": [
            "Python and PyTorch/TensorFlow proficiency",
            "NLP model development experience",
            "Production ML deployment experience",
        ],
        "nice_to_haves": [
            "PhD in CS or related field",
            "Published research papers",
            "Experience with LLMs and RAG systems",
        ],
        "location": "San Francisco, CA",
        "salary_range": "$160,000 - $220,000",
    },
    {
        "title": "Full Stack Web Developer",
        "department": "Product",
        "description": (
            "We need a Full Stack Developer to build and maintain our customer-facing web application. "
            "You will work across the React frontend and Node.js backend, collaborating closely "
            "with designers and product managers."
        ),
        "requirements": [
            "3+ years full stack development",
            "React/TypeScript frontend experience",
            "Node.js/Express backend experience",
            "PostgreSQL or MySQL database experience",
            "HTML/CSS and responsive design",
            "Git and agile workflow experience",
        ],
        "must_haves": [
            "React experience",
            "Node.js backend development",
            "SQL database experience",
        ],
        "nice_to_haves": [
            "GraphQL experience",
            "Docker/Kubernetes",
            "AWS deployment experience",
        ],
        "location": "New York, NY (Hybrid)",
        "salary_range": "$110,000 - $150,000",
    },
]

SEED_RESUMES = [
    {
        "filename": "alice_chen_resume.txt",
        "content": (
            "Alice Chen\nalice.chen@email.com | (555) 123-4567 | linkedin.com/in/alicechen\n\n"
            "SUMMARY\nSenior Python Developer with 7 years of experience building scalable web "
            "applications and REST APIs. Expert in Python, FastAPI, and cloud infrastructure.\n\n"
            "EXPERIENCE\nSenior Software Engineer | TechCorp Inc. | 2020 - Present\n"
            "- Designed and built microservices architecture serving 10M+ requests/day using FastAPI\n"
            "- Led migration from monolith to microservices, reducing deployment time by 60%\n"
            "- Implemented CI/CD pipeline with GitHub Actions and Docker\n"
            "- Mentored team of 4 junior developers\n\n"
            "Software Engineer | DataSoft LLC | 2017 - 2020\n"
            "- Built REST APIs with Django and Flask for data analytics platform\n"
            "- Designed PostgreSQL schemas handling 500GB+ data\n"
            "- Deployed services on AWS (ECS, Lambda, RDS)\n\n"
            "EDUCATION\nB.S. Computer Science | Stanford University | 2017\n\n"
            "SKILLS\nPython, FastAPI, Django, Flask, PostgreSQL, MySQL, AWS, Docker, Kubernetes, "
            "Git, CI/CD, REST APIs, Microservices, Redis, Elasticsearch"
        ),
    },
    {
        "filename": "bob_martinez_resume.txt",
        "content": (
            "Bob Martinez\nbob.martinez@email.com | (555) 234-5678\n\n"
            "SUMMARY\nML Engineer with 4 years experience in NLP and deep learning. "
            "Passionate about building production ML systems.\n\n"
            "EXPERIENCE\nML Engineer | AI Startup | 2021 - Present\n"
            "- Developed transformer-based NLP models for text classification (95% accuracy)\n"
            "- Built end-to-end ML pipeline with Airflow and MLflow\n"
            "- Deployed models on AWS SageMaker with autoscaling\n"
            "- Reduced inference latency by 40% through model optimization\n\n"
            "Data Scientist | BigData Co | 2020 - 2021\n"
            "- Built recommendation system serving 5M users\n"
            "- Implemented A/B testing framework\n"
            "- Created data dashboards with Python and Tableau\n\n"
            "EDUCATION\nM.S. Computer Science (ML focus) | MIT | 2020\n"
            "B.S. Mathematics | UC Berkeley | 2018\n\n"
            "SKILLS\nPython, PyTorch, TensorFlow, NLP, Transformers, Scikit-learn, "
            "Airflow, MLflow, AWS SageMaker, Docker, SQL, Spark"
        ),
    },
    {
        "filename": "carol_johnson_resume.txt",
        "content": (
            "Carol Johnson\ncarol.j@email.com | (555) 345-6789 | linkedin.com/in/carolj\n\n"
            "PROFESSIONAL SUMMARY\nFull stack developer with 5 years building web applications. "
            "Strong React and Node.js skills with database expertise.\n\n"
            "WORK HISTORY\nSenior Full Stack Developer | WebAgency | 2021 - Present\n"
            "- Built React/TypeScript frontend for SaaS platform with 50K+ users\n"
            "- Developed Node.js/Express REST API with PostgreSQL\n"
            "- Implemented real-time features with WebSocket\n"
            "- Led frontend architecture migration to Next.js\n\n"
            "Full Stack Developer | StartupXYZ | 2019 - 2021\n"
            "- Built e-commerce platform with React and Node.js\n"
            "- Designed responsive UI with Tailwind CSS\n"
            "- Implemented authentication with JWT and OAuth2\n"
            "- Deployed on AWS with Docker containers\n\n"
            "EDUCATION\nB.S. Software Engineering | Georgia Tech | 2019\n\n"
            "SKILLS\nReact, TypeScript, Node.js, Express, PostgreSQL, MySQL, HTML, CSS, "
            "Tailwind, Next.js, Docker, AWS, Git, Agile, GraphQL, REST APIs"
        ),
    },
    {
        "filename": "david_kim_resume.txt",
        "content": (
            "David Kim\ndkim@email.com | (555) 456-7890\n\n"
            "ABOUT ME\nJunior developer with 1 year of coding bootcamp experience. "
            "Eager to learn and grow in software development.\n\n"
            "EXPERIENCE\nJunior Developer Intern | SmallTech | 2024 - Present\n"
            "- Assisted in building features for internal tools\n"
            "- Fixed bugs in Python scripts\n"
            "- Wrote unit tests\n\n"
            "PROJECTS\n- Personal blog built with React\n"
            "- Todo app with Node.js backend\n\n"
            "EDUCATION\nCoding Bootcamp | CodeAcademy | 2024\n"
            "B.A. English Literature | State University | 2022\n\n"
            "SKILLS\nPython (basic), JavaScript, React (basic), HTML, CSS, Git"
        ),
    },
    {
        "filename": "elena_popov_resume.txt",
        "content": (
            "Elena Popov\nelenap@email.com | (555) 567-8901 | linkedin.com/in/elenapopov\n\n"
            "SUMMARY\nSenior Python developer with 8 years experience specializing in "
            "backend systems and data engineering. Strong SQL and cloud expertise.\n\n"
            "EXPERIENCE\nPrincipal Engineer | CloudScale Inc. | 2021 - Present\n"
            "- Architected event-driven system processing 50M events/day\n"
            "- Built REST and gRPC APIs with FastAPI serving 20K rps\n"
            "- Designed data warehouse schema on Snowflake\n"
            "- Led team of 8 engineers across 3 time zones\n\n"
            "Senior Developer | FinTech Corp | 2018 - 2021\n"
            "- Built high-performance trading API with Python/FastAPI\n"
            "- Implemented real-time data pipeline with Kafka and Spark\n"
            "- Managed PostgreSQL databases with 10TB+ data\n"
            "- Achieved 99.99% API uptime\n\n"
            "Software Engineer | WebServices LLC | 2016 - 2018\n"
            "- Developed RESTful APIs with Django\n"
            "- Built automated testing framework\n\n"
            "EDUCATION\nM.S. Computer Science | Carnegie Mellon | 2016\n"
            "B.S. Computer Engineering | University of Michigan | 2014\n\n"
            "SKILLS\nPython, FastAPI, Django, PostgreSQL, Redis, Kafka, Spark, AWS, GCP, "
            "Docker, Kubernetes, Terraform, CI/CD, REST APIs, gRPC, SQL, Data Engineering"
        ),
    },
    {
        "filename": "frank_obi_resume.txt",
        "content": (
            "Frank Obi\nfrankobi@email.com | (555) 678-9012\n\n"
            "SUMMARY\nDevOps engineer with Python scripting skills. 3 years experience "
            "in infrastructure automation and monitoring.\n\n"
            "EXPERIENCE\nDevOps Engineer | InfraCloud | 2022 - Present\n"
            "- Managed Kubernetes clusters across 3 regions\n"
            "- Built Python automation scripts for deployment\n"
            "- Implemented monitoring with Prometheus and Grafana\n"
            "- Wrote Terraform modules for AWS infrastructure\n\n"
            "Junior DevOps | HostCo | 2021 - 2022\n"
            "- Maintained CI/CD pipelines with Jenkins\n"
            "- Wrote Bash and Python scripts for automation\n"
            "- Managed Linux servers\n\n"
            "EDUCATION\nB.S. Information Technology | Ohio State | 2021\n\n"
            "SKILLS\nPython, Bash, Kubernetes, Docker, Terraform, AWS, Jenkins, "
            "GitHub Actions, Prometheus, Grafana, Linux, Ansible, CI/CD"
        ),
    },
    {
        "filename": "grace_liu_resume.txt",
        "content": (
            "Grace Liu\ngliu@email.com | (555) 789-0123 | linkedin.com/in/graceliu\n\n"
            "SUMMARY\nData scientist transitioning to ML engineering. 2 years of experience "
            "with Python, machine learning, and NLP.\n\n"
            "EXPERIENCE\nData Scientist | AnalyticsCo | 2023 - Present\n"
            "- Built NLP models for sentiment analysis using transformers\n"
            "- Created data pipelines with Python and SQL\n"
            "- Developed dashboards with Plotly and Streamlit\n"
            "- Fine-tuned BERT models for text classification\n\n"
            "Research Assistant | University Lab | 2021 - 2023\n"
            "- Published 2 papers on NLP techniques\n"
            "- Implemented attention mechanisms in PyTorch\n"
            "- Built dataset processing pipelines\n\n"
            "EDUCATION\nM.S. Data Science | Columbia University | 2023\n"
            "B.S. Statistics | UCLA | 2021\n\n"
            "SKILLS\nPython, PyTorch, TensorFlow, NLP, BERT, Transformers, "
            "Scikit-learn, SQL, Pandas, NumPy, Matplotlib, Streamlit"
        ),
    },
    {
        "filename": "hassan_ahmed_resume.txt",
        "content": (
            "Hassan Ahmed\nhahmed@email.com | (555) 890-1234\n\n"
            "SUMMARY\nFrontend developer specializing in React and modern JavaScript. "
            "4 years building responsive web applications.\n\n"
            "EXPERIENCE\nSenior Frontend Developer | UXStudio | 2022 - Present\n"
            "- Built complex React applications with TypeScript\n"
            "- Implemented state management with Redux and React Query\n"
            "- Created reusable component library used across 5 products\n"
            "- Improved Lighthouse performance score from 45 to 92\n\n"
            "Frontend Developer | AppMakers | 2020 - 2022\n"
            "- Developed React applications for e-commerce clients\n"
            "- Built responsive layouts with CSS Grid and Flexbox\n"
            "- Integrated REST APIs and WebSocket connections\n\n"
            "EDUCATION\nB.S. Computer Science | UT Austin | 2020\n\n"
            "SKILLS\nReact, TypeScript, JavaScript, Redux, Next.js, HTML, CSS, "
            "Tailwind, Node.js (basic), REST APIs, GraphQL, Git, Agile, Figma"
        ),
    },
]


async def seed():
    await init_db()

    async with async_session() as db:
        users = [
            User(
                email="admin@ats.local",
                hashed_password=hash_password("admin123"),
                full_name="Demo Admin",
                role="admin",
            ),
            User(
                email="recruiter@ats.local",
                hashed_password=hash_password("recruiter123"),
                full_name="Jane Recruiter",
                role="recruiter",
            ),
            User(
                email="manager@ats.local",
                hashed_password=hash_password("manager123"),
                full_name="John Manager",
                role="hiring_manager",
            ),
        ]

        from sqlalchemy import select
        for user in users:
            existing = await db.execute(select(User).where(User.email == user.email))
            if not existing.scalar_one_or_none():
                db.add(user)
        await db.commit()

        admin = (await db.execute(select(User).where(User.email == "admin@ats.local"))).scalar_one()

        for job_data in SEED_JOBS:
            existing = await db.execute(select(Job).where(Job.title == job_data["title"]))
            if existing.scalar_one_or_none():
                continue
            job = Job(created_by=admin.id, **job_data)
            db.add(job)
        await db.commit()

        upload_dir = Path("data/uploads")
        upload_dir.mkdir(parents=True, exist_ok=True)

        for resume_data in SEED_RESUMES:
            existing = await db.execute(select(Resume).where(Resume.filename == resume_data["filename"]))
            if existing.scalar_one_or_none():
                continue

            file_path = upload_dir / resume_data["filename"]
            file_path.write_text(resume_data["content"])

            from ats.parsing.resume_parser import parse_resume, normalize_skill
            parsed = parse_resume(file_path)

            resume = Resume(
                filename=resume_data["filename"],
                file_path=str(file_path),
                file_type="txt",
                raw_text=parsed.raw_text,
                parsed_data=parsed.model_dump(),
                parse_confidence=parsed.parse_confidence,
                skills=[normalize_skill(s) for s in parsed.skills],
                experience_years=parsed.experience_years,
                education=parsed.education,
                contact_info=parsed.contact_info,
                sections=[s.model_dump() for s in parsed.sections],
            )
            db.add(resume)
        await db.commit()

    print("Seed data loaded: 3 users, 3 jobs, 8 resumes")


if __name__ == "__main__":
    asyncio.run(seed())
