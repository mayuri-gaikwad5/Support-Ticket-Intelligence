
from ai_engine.classification.gemini_classifier import (
    classify_ticket_with_gemini,
)


TEST_CASES = [
    {
        "name": "Single category",
        "ticket": "I cannot log in because my account password is not being accepted.",
    },
    {
        "name": "Application performance",
        "ticket": "The attendance dashboard takes several minutes to load.",
    },
    {
        "name": "Multiple categories",
        "ticket": "I cannot log in, and the attendance dashboard freezes whenever I open it.",
    },
    {
        "name": "Technical issue",
        "ticket": "The export button crashes the application with an unexpected server error.",
    },
    {
        "name": "Data reporting",
        "ticket": "The attendance report is missing records for several employees.",
    },
    {
        "name": "Out of scope",
        "ticket": "Suggest some good tourist places to visit during my vacation.",
    },
    {
        "name": "Insufficient information",
        "ticket": "The application is not working properly.",
    },
    {
        "name": "Slow report generation",
        "ticket": "The monthly attendance report takes several minutes to generate, but eventually downloads successfully.",
    },
    {
        "name": "Failed report generation",
        "ticket": "I receive an internal server error whenever I try to generate the monthly attendance report.",
    },
    {
        "name": "Incorrect report data",
        "ticket": "The attendance report generates successfully, but the total attendance figures are incorrect.",
    },
    {
        "name": "Two unrelated issues",
        "ticket": "My account is locked, and the payment system has charged me twice for the same subscription.",
    },
    {
        "name": "Three distinct issues",
        "ticket": "I cannot reset my password, the dashboard loads very slowly, and my monthly report contains missing employee records.",
    },
    {
        "name": "Same category, multiple symptoms",
        "ticket": "The application is extremely slow, pages freeze frequently, and loading takes several minutes.",
    },
    {
        "name": "Hardware support",
        "ticket": "The office printer is making unusual noises and is not printing documents.",
    },
    {
        "name": "Feature request",
        "ticket": "Please add an option to automatically export monthly attendance reports as PDF files.",
    },
    {
        "name": "General inquiry",
        "ticket": "How can I filter the existing attendance report to display records for a particular department?",
    },
    {
        "name": "Ambiguous request",
        "ticket": "Something is wrong with the attendance system, and I am unable to complete my work.",
    },
]


for test in TEST_CASES:
    print("\n" + "=" * 65)
    print("TEST:", test["name"])
    print("TICKET:", test["ticket"])

    try:
        result = classify_ticket_with_gemini(test["ticket"])

        print("STATUS:", result["status"])
        print("PRIMARY:", result["primary_category"])
        print("SECONDARY:", result["secondary_categories"])
        print("ISSUES:", result["identified_issues"])
        print("REASON:", result["reason"])

    except Exception as exc:
        print("ERROR:", str(exc))
