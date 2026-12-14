"""Made-up certificates in the layouts of common issuers (checked 2026-12-14 against public
examples of each). Everyone, every number and every link is invented; only the order of
the lines and the kind of wording follow each issuer.

Each entry: (issuer layout, certificate text, the title it must give, skills the title
must name). The recipient is always "Test Student" (the profile's display name).
"""

RECIPIENT = "Test Student"

LAYOUTS: list[tuple[str, str, str, set[str]]] = [
    (
        "coursera-course",
        "Jan 12, 2026\nTest Student\nhas successfully completed\nSQL for Data Science\n"
        "an online non-credit course authorized by Example University and offered through "
        "Coursera\nVerify at: https://coursera.org/verify/ABCD1234",
        "SQL for Data Science",
        {"sql", "data-science"},
    ),
    (
        "coursera-professional",
        "Sep 16, 2025\nTest Student\nhas successfully completed the online, non-credit "
        "Professional Certificate\nGoogle Data Analytics\nThose who earn the Google Data "
        "Analytics Professional Certificate have completed eight courses.",
        "Google Data Analytics",
        {"data-analysis"},
    ),
    (
        "edx",
        "VERIFIED CERTIFICATE of Achievement\nThis is to certify that\nTest Student\n"
        "successfully completed and received a passing grade in\nCS50x: Introduction to "
        "Computer Science\na course of study offered by HarvardX, an online learning "
        "initiative of Harvard University.",
        "CS50x: Introduction to Computer Science",
        set(),  # computer science is a field, not a skill in the list
    ),
    (
        "udemy",
        "CERTIFICATE OF COMPLETION\nPython for Data Science and Machine Learning Bootcamp\n"
        "Instructors Test Teacher\nTest Student\nDate Jan 5, 2026\nLength 25 total hours\n"
        "Certificate no: UC-1234abcd\nCertificate url: ude.my/UC-1234abcd",
        "Python for Data Science and Machine Learning Bootcamp",
        {"python", "data-science", "machine-learning"},
    ),
    (
        "linkedin-learning",
        "Certificate of Completion\nCongratulations, Test Student\nExcel Essential Training "
        "(Microsoft 365)\nCourse completed on Jan 03, 2026 at 10:20AM UTC • 2 hours 5 min\n"
        "By continuing to learn, you have expanded your perspective.",
        "Excel Essential Training (Microsoft 365)",
        {"excel"},
    ),
    (
        "freecodecamp",
        "freeCodeCamp\nThis certifies that\nTest Student\nsuccessfully completed the\n"
        "Responsive Web Design\nDeveloper Certification\non January 2, 2026\nrepresenting "
        "approximately 300 hours of work",
        "Responsive Web Design",
        {"responsive-design"},
    ),
    (
        "cisco-netacad",
        "Certificate of Course Completion\nTest Student\nhas successfully achieved student "
        "level credential for completing CCNA: Introduction to Networks course administered "
        "by the undersigned instructor. The student was able to proficiently:\nConfigure a "
        "small network with security best practices.",
        "CCNA: Introduction to Networks",
        {"cisco"},
    ),
    (
        "microsoft",
        "Test Student\nhas successfully completed the requirements to be recognized as a\n"
        "Microsoft Certified: Azure Fundamentals\nDate of achievement: January 9, 2026\n"
        "Certification number: ABCD12-34EF56",
        "Microsoft Certified: Azure Fundamentals",
        {"azure"},
    ),
    (
        "aws",
        "AWS Certified\nCloud Practitioner\nTest Student\nhas successfully completed the AWS "
        "Certification requirements and has been recognized as AWS Certified Cloud "
        "Practitioner\nValidation number: ABC123",
        "AWS Certified Cloud Practitioner",
        {"aws"},
    ),
    (
        "hackerrank",
        "CERTIFICATE OF ACCOMPLISHMENT\nTest Student\nhas successfully cleared the assessment "
        "for the skill\nPython (Basic)\nChief Technology Officer, HackerRank\n14 Dec, 2025",
        "Python (Basic)",
        {"python"},
    ),
    (
        "datacamp",
        "STATEMENT OF ACCOMPLISHMENT\nTest Student\nhas completed the following course:\n"
        "Introduction to Python\n4 hours\nJanuary 3, 2026",
        "Introduction to Python",
        {"python"},
    ),
    (
        "kaggle",
        "Certificate of Completion\nTest Student\nIntro to Machine Learning\nJanuary 1, 2026\n"
        "Head of Kaggle Learn",
        "Intro to Machine Learning",
        {"machine-learning"},
    ),
    (
        "openclassrooms",
        "Certificat de réussite\nTest Student\na validé et obtenu le certificat\nApprenez à "
        "programmer en Python\nCertificat n° 1234567890 - Délivré le 5 novembre 2025",
        "Apprenez à programmer en Python",
        {"python"},
    ),
    (
        "nvidia",
        "CERTIFICATE OF COMPETENCY\nThis certificate is awarded to\nTest Student\nfor "
        "demonstrating competence in the completion of\nFundamentals of Deep Learning\n"
        "Senior Director, Developer Programs, NVIDIA",
        "Fundamentals of Deep Learning",
        {"deep-learning"},
    ),
]
