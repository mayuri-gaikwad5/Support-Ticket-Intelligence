from ai_engine.sentiment.evaluation.cardiff_sentiment import analyze_sentiment as analyze_with_cardiff
from ai_engine.sentiment.models.horizon_sentiment import analyze_sentiment as analyze_with_horizon


test_tickets = [
    # NEUTRAL TICKETS
    {
        "id": 1,
        "text": "I am unable to connect to the office Wi-Fi. Please check the network connection.",
        "expected": "Neutral",
        "reason": "Factual technical issue without expressed emotion."
    },
    {
        "id": 2,
        "text": "Please install Microsoft Teams on my laptop. I need it for tomorrow's meeting.",
        "expected": "Neutral",
        "reason": "Software installation request."
    },
    {
        "id": 3,
        "text": "URGENT: The shared department folder is not accessible. Please restore access before the scheduled meeting.",
        "expected": "Neutral",
        "reason": "Urgent request without negative emotional language."
    },
    {
        "id": 4,
        "text": "My laptop displays error code 0x80070005 when I try to open the application. Please investigate.",
        "expected": "Neutral",
        "reason": "Factual technical error."
    },
    {
        "id": 5,
        "text": "I need access to the HR portal to download my salary slip. Please provide the required permissions.",
        "expected": "Neutral",
        "reason": "Routine access request."
    },

    # NEGATIVE TICKETS
    {
        "id": 6,
        "text": "I have been unable to access my account for three days. This repeated problem is extremely frustrating.",
        "expected": "Negative",
        "reason": "Explicit frustration about an unresolved issue."
    },
    {
        "id": 7,
        "text": "The application keeps crashing even after multiple repairs. I am very disappointed with the support.",
        "expected": "Negative",
        "reason": "Explicit dissatisfaction with repeated failures."
    },
    {
        "id": 8,
        "text": "I reported the network issue last week, but nobody has resolved it. This delay is unacceptable.",
        "expected": "Negative",
        "reason": "Dissatisfaction with delayed resolution."
    },
    {
        "id": 9,
        "text": "I cannot complete my work because the system keeps failing. I am extremely unhappy with this service.",
        "expected": "Negative",
        "reason": "Clear expression of unhappiness."
    },
    {
        "id": 10,
        "text": "Thank you for the response, but the problem is still happening. I am frustrated that this has not been fixed.",
        "expected": "Negative",
        "reason": "Polite opening followed by explicit frustration."
    },

    # POSITIVE TICKETS
    {
        "id": 11,
        "text": "Thank you for resolving my login issue so quickly. I appreciate your excellent support.",
        "expected": "Positive",
        "reason": "Appreciation for quick issue resolution."
    },
    {
        "id": 12,
        "text": "The new software installation was completed successfully. Everything is working perfectly now.",
        "expected": "Positive",
        "reason": "Positive feedback about successful service."
    },
    {
        "id": 13,
        "text": "I received access to the shared folder. The support team was very helpful and professional.",
        "expected": "Positive",
        "reason": "Clear appreciation for the support team."
    },
    {
        "id": 14,
        "text": "The network connection is stable now. Thank you for your quick assistance.",
        "expected": "Positive",
        "reason": "Gratitude after successful resolution."
    },
    {
        "id": 15,
        "text": "I am very satisfied with the technical support. The issue was handled efficiently.",
        "expected": "Positive",
        "reason": "Explicit satisfaction with technical support."
    },

    # ADDITIONAL NEUTRAL TICKETS
    {
        "id": 16,
        "text": "The printer in the accounts department is showing an offline status. Please check its connection.",
        "expected": "Neutral",
        "reason": "Factual hardware issue without expressed dissatisfaction."
    },
    {
        "id": 17,
        "text": "Could you please reset my password? I am unable to sign in to the employee portal.",
        "expected": "Neutral",
        "reason": "Routine password reset and access request."
    },
    {
        "id": 18,
        "text": "The application takes approximately two minutes to load after login. Please investigate the loading time.",
        "expected": "Neutral",
        "reason": "Objective performance issue without emotional language."
    },
    {
        "id": 19,
        "text": "Please create an email account for the new employee joining the finance team on Monday.",
        "expected": "Neutral",
        "reason": "Routine administrative support request."
    },
    {
        "id": 20,
        "text": "I cannot connect to the VPN while working remotely. Please check whether my account has the correct permissions.",
        "expected": "Neutral",
        "reason": "Factual connectivity and access request."
    },

    # ADDITIONAL NEGATIVE TICKETS
    {
        "id": 21,
        "text": "I have contacted the helpdesk several times about this issue, but nothing has improved. I am tired of repeating the same request.",
        "expected": "Negative",
        "reason": "Explicit frustration with repeated unsuccessful support requests."
    },
    {
        "id": 22,
        "text": "The replacement laptop arrived with the same problem as the previous one. This is extremely disappointing.",
        "expected": "Negative",
        "reason": "Clear disappointment with an unsuccessful replacement."
    },
    {
        "id": 23,
        "text": "My account was locked again without any explanation. This repeated disruption is unacceptable.",
        "expected": "Negative",
        "reason": "Explicit dissatisfaction with repeated account problems."
    },
    {
        "id": 24,
        "text": "I followed all the instructions provided by support, but the issue remains unresolved. I am very unhappy with this service.",
        "expected": "Negative",
        "reason": "Direct expression of unhappiness with unresolved support."
    },
    {
        "id": 25,
        "text": "The system failed during an important presentation, and I received no useful assistance. I am extremely dissatisfied.",
        "expected": "Negative",
        "reason": "Strong dissatisfaction with service and lack of assistance."
    },

    # ADDITIONAL POSITIVE TICKETS
    {
        "id": 26,
        "text": "The IT team configured my new laptop perfectly. I appreciate how smoothly the process was handled.",
        "expected": "Positive",
        "reason": "Appreciation for successful and smooth support."
    },
    {
        "id": 27,
        "text": "Thank you for restoring my access so quickly. Your assistance made it easy to continue my work.",
        "expected": "Positive",
        "reason": "Gratitude for quick and effective resolution."
    },
    {
        "id": 28,
        "text": "The updated application is working much better now. I am pleased with the improvement.",
        "expected": "Positive",
        "reason": "Explicit satisfaction with the software improvement."
    },
    {
        "id": 29,
        "text": "The support representative was patient, helpful, and professional throughout the process. Excellent service.",
        "expected": "Positive",
        "reason": "Positive feedback about the support experience."
    },
    {
        "id": 30,
        "text": "My email issue has been resolved, and everything is functioning correctly. Thank you for your assistance.",
        "expected": "Positive",
        "reason": "Gratitude and confirmation of successful resolution."
    }

]



if __name__ == "__main__":

    print("\nSENTIMENT MODEL COMPARISON RESULTS")
    print("=" * 100)

    baseline_correct = 0
    challenger_correct = 0

    for ticket in test_tickets:

        baseline_result = analyze_with_cardiff(ticket["text"])
        challenger_result = analyze_with_horizon(ticket["text"])

        expected = ticket["expected"]

        baseline_predicted = baseline_result["sentiment"]
        challenger_predicted = challenger_result["sentiment"]

        baseline_pass = baseline_predicted == expected
        challenger_pass = challenger_predicted == expected

        if baseline_pass:
            baseline_correct += 1

        if challenger_pass:
            challenger_correct += 1

        print(f"\nTicket ID: {ticket['id']}")
        print(f"Text: {ticket['text']}")
        print(f"Expected Sentiment: {expected}")
        print(f"Reason: {ticket['reason']}")

        print("\nBaseline Model (CardiffNLP):")
        print(f"Predicted: {baseline_predicted}")
        print(f"Score: {baseline_result['score']}")
        print(f"Result: {'PASS' if baseline_pass else 'MISMATCH'}")

        print("\nChallenger Model (Horizon Labs):")
        print(f"Predicted: {challenger_predicted}")
        print(f"Score: {challenger_result['score']}")
        print(f"Result: {'PASS' if challenger_pass else 'MISMATCH'}")

        print("-" * 100)

    total = len(test_tickets)

    print("\nFINAL MODEL COMPARISON")
    print("=" * 100)

    print(f"Total Test Tickets: {total}")

    print("\nBaseline Model (CardiffNLP):")
    print(f"Correct Predictions: {baseline_correct}/{total}")
    print(f"Agreement: {(baseline_correct / total) * 100:.2f}%")

    print("\nChallenger Model (Horizon Labs):")
    print(f"Correct Predictions: {challenger_correct}/{total}")
    print(f"Agreement: {(challenger_correct / total) * 100:.2f}%")

    print("\n" + "=" * 100)
