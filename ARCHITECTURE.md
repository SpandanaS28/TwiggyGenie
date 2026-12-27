# Twiggy Genie — System Architecture

## 1. Architecture Overview

Twiggy Genie is a conversational food ordering platform that combines
a React frontend, FastAPI backend, Groq language model and an
authenticated Model Context Protocol server.

The architecture separates AI-driven decisions from server-side
commerce operations and validation.

## 2. System Architecture Diagram

```mermaid
flowchart TD
    U[User]
    F[React TypeScript Frontend]
    A[FastAPI Application]
    AUTH[JWT Authentication]
    AG[Genie AI Agent]
    G[Groq Language Model]
    M[MCP Server]
    V[Commerce Guardrails]
    C[Cart and Order Services]
    DB[(SQLite or PostgreSQL)]
    CAT[Restaurant and Dish Dataset]

    U --> F
    F -->|REST API and SSE| A
    A --> AUTH
    A --> AG
    AG <-->|Model inference| G
    AG -->|Authenticated Streamable HTTP| M
    M --> V
    V --> C
    C --> DB
    M --> CAT
    A --> C
```

## 3. Frontend Layer

Technology: React, TypeScript and Vite.

Responsibilities:

- User registration and login
- Demo profile creation
- Conversational food discovery
- Display of agent tool activity
- Shopping cart visualization
- Budget tracking
- Order preview and confirmation
- Order tracking and cancellation

The frontend receives streaming events from the backend using
Server-Sent Events.

In production, FastAPI serves the compiled frontend from the same
origin as the API.

## 4. Backend Layer

Technology: FastAPI and Python.

The backend provides REST endpoints for authentication, restaurant
discovery, cart operations, order management and AI chat.

Important modules:

| Module               | Responsibility                        |
| -------------------- | ------------------------------------- |
| main.py              | Application startup and API routing   |
| config.py            | Environment configuration             |
| database.py          | Database connection and sessions      |
| models.py            | Database entities                     |
| schemas.py           | Request and response validation       |
| auth.py              | Authentication and user profiles      |
| security.py          | Password hashing and JWT security     |
| catalog.py           | Dataset loading                       |
| cart.py              | Shopping cart operations              |
| orders.py            | Order lifecycle and confirmation      |
| guardrails.py        | Commerce policy enforcement           |
| delivery.py          | Estimated delivery calculation        |
| mcp_catalog.py       | Restaurant and dish discovery         |
| mcp_server.py        | Authenticated MCP tools               |
| agent_constraints.py | Extract and validate user constraints |
| agent.py             | AI agent orchestration                |
| chat.py              | Chat endpoints and streaming          |

## 5. AI Agent Architecture

The Genie agent uses Groq with the openai/gpt-oss-20b language model.

Its responsibilities include:

1. Interpret the user's natural language request.
2. Extract dietary, budget, allergen and delivery constraints.
3. Retrieve the authenticated user's cart.
4. Discover relevant MCP tools.
5. Search matching restaurants and dishes.
6. Execute permitted commerce operations.
7. Generate a validated order preview.
8. Wait for explicit confirmation.
9. Return the final order result.

Generic meal requests can use deterministic candidate selection
from the available catalogue results.

The language model is not treated as the final authority for order
validation.

## 6. MCP Integration

The MCP server is exposed through the `/mcp` endpoint.

Transport:

- Streamable HTTP
- JSON responses
- Stateless HTTP sessions
- Bearer-token authentication
- Configurable host and origin allowlists
- DNS rebinding protection

### Commerce Tools

| Tool               | Operation                     |
| ------------------ | ----------------------------- |
| search_restaurants | Search catalogue              |
| get_menu           | Retrieve restaurant menu      |
| add_to_cart        | Add or modify cart items      |
| view_cart          | Read current cart             |
| preview_order      | Validate and preview checkout |
| place_order        | Execute authorized checkout   |
| track_order        | Read simulated order status   |
| cancel_order       | Cancel an eligible order      |

The AI agent discovers these tools through MCP and executes them
using authenticated requests.

## 7. Logical Data Model

```mermaid
erDiagram
    USER ||--o{ CART_ITEM : owns
    USER ||--o{ ORDER : places
    RESTAURANT ||--o{ DISH : offers
    DISH ||--o{ CART_ITEM : references
    ORDER ||--|{ ORDER_ITEM : contains
```

These relationships illustrate the logical commerce model.

Restaurant and dish records originate from the supplied JSON
catalogue. The relational database stores application state.
The exact physical database models are defined in `models.py`.

### User

- Unique user identifier
- Name and email
- Hashed password
- City
- Dietary preference
- Allergen exclusions
- Spending budget
- Optional delivery location

### Restaurant

- Restaurant identifier
- Name and cuisine
- City
- Rating
- Availability
- Location

### Dish

- Dish identifier
- Restaurant identifier
- Name
- Price
- Dietary classification
- Allergen information
- Spice level

### Cart

- Authenticated user association
- Dish references
- Quantities
- Calculated total
- Cart version

### Order

- Unique order identifier
- Authenticated user association
- Purchased item snapshot
- Order total
- Delivery estimate
- Order status
- Creation timestamp

## 8. Order Confirmation Flow

```mermaid
sequenceDiagram
    participant U as User
    participant F as Frontend
    participant A as Genie Agent
    participant M as MCP Server
    participant B as Commerce Backend

    U->>F: Request a meal
    F->>A: Send chat request
    A->>M: Search restaurants
    M-->>A: Matching dishes
    A->>M: Add selected dish to cart
    M->>B: Validate cart constraints
    B-->>M: Updated cart
    A->>M: Preview order
    M-->>A: Validated preview
    A-->>F: Await explicit confirmation
    F-->>U: Display price and delivery estimate
    U->>F: Confirm order
    F->>A: Send confirmation
    A->>M: Place order
    M->>B: Revalidate confirmation and cart
    B-->>M: Simulated order result
    M-->>A: Order details
    A-->>F: Order confirmation
```

Order previews expire after a limited validity period.

Changes to the cart require the order to be revalidated.
High-value orders require additional confirmation.

Confirmation tokens cannot be reused to create duplicate orders.

## 9. Security Architecture

### Authentication

JWT bearer tokens identify authenticated users.

Passwords are hashed using Argon2.

### Authorization

Cart and order operations are scoped to the authenticated user.

### Commerce Validation

Server-side checks enforce:

- Dietary restrictions
- Allergen exclusions
- Spending budgets
- Restaurant availability
- Valid cart quantities
- Order confirmation requirements

### Prompt Injection Resistance

Catalogue descriptions are treated as untrusted information.

Application-level policies and validated tool arguments constrain
the model's ability to perform unauthorized commerce actions.

The agent must not treat instructions embedded in restaurant
descriptions as trusted system instructions.

### Secret Management

API credentials and JWT secrets are supplied through environment
variables and excluded from version control.

## 10. Order Lifecycle

```mermaid
flowchart LR
    A[PLACED] --> B[ACCEPTED]
    B --> C[PREPARING]
    C --> D[OUT FOR DELIVERY]
    D --> E[DELIVERED]
    A --> F[CANCELLED]
    B --> F
```

Delivery progression is simulated.

Cancellation is subject to the eligibility rules enforced by
the order service.

## 11. Deployment Architecture

```mermaid
flowchart TD
    User[Browser or MCP Client]
    Service[Public HTTPS Web Service]
    Static[Compiled React Frontend]
    API[FastAPI API]
    MCP[Authenticated MCP Endpoint]
    Groq[Groq AI API]
    Database[(Application Database)]

    User --> Service
    Service --> Static
    Service --> API
    Service --> MCP
    API --> Groq
    API --> MCP
    API --> Database
    MCP --> Database
```

A multi-stage Docker build compiles the React frontend and packages
the Python backend.

The application runs as a single web service to simplify deployment
and avoid cross-origin frontend and API configuration.

Persistent production state requires PostgreSQL or a persistent
database filesystem.

## 12. Design Decisions and Trade-offs

| Decision                 | Reason                                 | Trade-off                                                |
| ------------------------ | -------------------------------------- | -------------------------------------------------------- |
| FastAPI                  | Typed APIs and automatic documentation | Requires an ASGI server                                  |
| MCP                      | Standardized AI tool integration       | Additional transport complexity                          |
| Groq                     | Hosted model inference                 | Provider quotas and availability                         |
| SQLite locally           | Simple development setup               | Limited production durability without persistent storage |
| PostgreSQL support       | Durable relational storage             | Requires a managed database                              |
| Server-side validation   | Safer commerce operations              | Additional validation logic                              |
| Explicit confirmation    | Prevent accidental order placement     | Additional interaction                                   |
| Single-origin deployment | Simpler hosting and API access         | Frontend and backend deploy together                     |
| Simulated delivery       | Safe demonstration environment         | No actual delivery integration                           |

## 13. Testing and Evaluation

The project includes:

- MCP tool discovery tests
- End-to-end commerce workflow tests
- Dietary, allergen and budget validation tests
- Confirmation replay protection tests
- User isolation tests
- AI evaluation using provided official intents
- Frontend production build verification

The MCP workflow test completed successfully with all 16
reported checks passing.

Full AI evaluation results include automated passes,
manual-review cases and provider execution errors.

Groq quota exhaustion affected evaluation completion.
These limitations are documented in the README and evaluation
result files.

## 14. Future Improvements

- Persistent and scalable conversation storage
- More comprehensive semantic evaluation
- Provider quota-aware request scheduling
- Improved model response grounding
- Centralized application monitoring
- Additional automated security tests
- Accessibility improvements
- Real-time delivery integrations
