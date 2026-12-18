# SupportIQ – API Documentation

## 1. Overview

SupportIQ is an AI-powered support ticket intelligence system. Its backend exposes REST API endpoints for ticket category classification, sentiment analysis, and retrieval of similar historical tickets.

### Base URL

```text
http://127.0.0.1:8000
```

### API Documentation Interface

FastAPI provides an interactive Swagger UI:

```text
http://127.0.0.1:8000/docs
```

### Common Request Format

- Content-Type: `application/json`
- HTTP method: `POST`
- Request body: JSON

---

## 2. Category Classification API

### Endpoint

```http
POST /api/classify-category
```

### Description

Classifies a support ticket into one of the eight predefined categories and provides category scores. It also evaluates whether the ticket is within the intended organizational IT support scope.

### Request Body

```json
{
  "description": "I am unable to access my company email account. Please help."
}
```

| Field | Type | Required | Description |
|---|---|---|---|
| description | String | Yes | Ticket description; minimum 5 and maximum 5000 characters. |

### Successful Response – HTTP 200

The following is an actual response captured from the running API:

```json
{
  "success": true,
  "status": "classified",
  "is_in_scope": true,
  "predicted_category": "Account / Authentication",
  "category_score": 0.634870707988739,
  "category_scores": {
    "Account / Authentication": 0.634870707988739,
    "Other": 0.09488546848297119,
    "Application Performance": 0.06259770691394806,
    "Technical Issue": 0.0581233985722065,
    "Data / Reporting Issue": 0.047249309718608856,
    "General Inquiry": 0.04586922749876976,
    "Payment / Billing": 0.0302751362323761,
    "Feature Request": 0.026129014790058136
  },
  "scope_scores": {
    "A support request related to organizational software, IT systems, user accounts, billing, application performance, or business data": 0.949948787689209,
    "A request unrelated to organizational software or IT support, such as personal travel planning, food, entertainment, or general life advice": 0.05005122348666191
  }
}
```

### Response Fields

| Field | Description |
|---|---|
| success | Indicates whether the API request succeeded. |
| status | Classification processing status. |
| is_in_scope | Indicates whether the ticket is within the supported domain. |
| predicted_category | Predicted ticket category. |
| category_score | Score associated with the predicted category. |
| category_scores | Scores for all eight categories. |
| scope_scores | Scores for the in-scope and out-of-scope descriptions. |

**Note:** Scores are decimal values between 0 and 1. They are model scores and should not automatically be interpreted as calibrated probabilities.

### Error Responses

| HTTP Status | Description |
|---|---|
| 400 | Invalid ticket description or validation error raised by the classification component. |
| 422 | Request body validation failed. |
| 500 | Category classification failed due to an internal error. |

---

## 3. Sentiment Analysis API

### Endpoint

```http
POST /api/analyze-sentiment
```

### Description

Analyzes the emotional tone of a support ticket and predicts one of three sentiment classes:

- Positive
- Negative
- Neutral

Sentiment analysis is performed independently of business priority. Negative sentiment alone does not determine ticket priority.

### Request Body

```json
{
  "description": "I am unable to access my company email account. Please help."
}
```

| Field | Type | Required | Description |
|---|---|---|---|
| description | String | Yes | Ticket description; minimum 5 and maximum 5000 characters. |

### Successful Response – HTTP 200

Example response:

```json
{
  "success": true,
  "sentiment": "Negative",
  "score": 0.9813,
  "model": "Horizon-Labs/multilingual-sentiment-small"
}
```

*The sentiment and score above are an example from a previous test. Actual results depend on the submitted ticket.*

### Response Fields

| Field | Description |
|---|---|
| success | Indicates whether the API request succeeded. |
| sentiment | Predicted sentiment: Positive, Negative, or Neutral. |
| score | Model confidence-like score for the predicted sentiment. |
| model | Name of the sentiment analysis model used. |

### Error Responses

| HTTP Status | Description |
|---|---|
| 400 | Invalid or empty ticket description. |
| 422 | Request body validation failed. |
| 500 | Sentiment analysis failed due to an internal error. |

---

## 4. Similar Historical Tickets API

### Endpoint

```http
POST /api/similar-tickets
```

### Description

Retrieves historical support tickets that are semantically similar to the submitted ticket description. Results are ranked according to their similarity scores.

The API supports retrieving a configurable number of results.

### Request Body

```json
{
  "description": "I am unable to access my company email account. Please help.",
  "top_k": 5
}
```

| Field | Type | Required | Description |
|---|---|---|---|
| description | String | Yes | Ticket description; minimum 5 and maximum 5000 characters. |
| top_k | Integer | No | Number of similar tickets to retrieve. Default: 5; minimum: 1; maximum: 10. |

### Successful Response – HTTP 200

Example response structure:

```json
{
  "success": true,
  "query": "I am unable to access my company email account. Please help.",
  "total_results": 5,
  "results": [
    {
      "rank": 1,
      "ticket_text": "Example historical ticket description",
      "ticket_ids": ["8758"],
      "category_labels": ["Account / Authentication"],
      "similarity_score": 0.6364
    }
  ]
}
```

*This is an illustrative response structure. The ticket text, IDs, category labels, and scores shown here are examples, not a captured complete API response.*

### Response Fields

| Field | Description |
|---|---|
| success | Indicates whether the API request succeeded. |
| query | Original ticket description submitted for retrieval. |
| total_results | Number of similar tickets returned. |
| results | List of retrieved historical tickets. |
| rank | Position of the result in the ranked list. |
| ticket_text | Description of the historical ticket. |
| ticket_ids | Associated historical ticket ID or IDs. |
| category_labels | Category labels associated with the historical ticket. |
| similarity_score | Similarity score between the submitted ticket and retrieved ticket. |

### Error Responses

| HTTP Status | Description |
|---|---|
| 400 | Invalid ticket description or validation error raised by the retrieval component. |
| 422 | Request body validation failed. |
| 500 | Ticket retrieval failed due to an internal error. |

---

## 5. Frontend Integration

The React frontend communicates with the FastAPI backend using HTTP POST requests.

The current ticket analysis workflow is:

1. The user enters a support ticket description.
2. The frontend sends the description to `/api/classify-category`.
3. The backend returns the predicted category and classification scores.
4. The frontend sends the description to `/api/analyze-sentiment`.
5. The backend returns the predicted sentiment and model score.
6. The frontend sends the description and `top_k` value to `/api/similar-tickets`.
7. The backend returns relevant historical tickets.
8. The frontend displays the available analysis results.

### Example Frontend API URLs

```text
POST http://127.0.0.1:8000/api/classify-category

POST http://127.0.0.1:8000/api/analyze-sentiment

POST http://127.0.0.1:8000/api/similar-tickets
```

---

## 6. Input Validation and Error Handling

The API uses Pydantic request models to validate incoming ticket descriptions.

Current input constraints:

- Description must be a string.
- Minimum description length: 5 characters.
- Maximum description length: 5000 characters.
- The similar-ticket API accepts `top_k` values from 1 to 10.
- The default `top_k` value is 5.

The backend returns appropriate HTTP error responses when validation or processing fails.

---

## 7. Current API Implementation Scope

The following API endpoints are currently implemented:

| API Endpoint | Functionality | Status |
|---|---|---|
| `POST /api/classify-category` | Ticket category classification | Implemented |
| `POST /api/analyze-sentiment` | Ticket sentiment analysis | Implemented |
| `POST /api/similar-tickets` | Similar historical ticket retrieval | Implemented |

Other project capabilities described in the overall requirements, such as priority detection, team recommendation, resolution recommendation, ticket summarization, ticket management, dashboard analytics, and bulk CSV processing, are not documented here as implemented API endpoints.

This document describes the three currently implemented APIs and their available request and response structures.

---

## 8. Running the Backend

From the project root directory, activate the virtual environment and run:

```powershell
python -m uvicorn backend.app.main:app --reload
```

The backend runs at:

```text
http://127.0.0.1:8000
```

Open the following URL to test the APIs:

```text
http://127.0.0.1:8000/docs
```
