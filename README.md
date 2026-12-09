# BeMyGuest

**Meet new people, share a meal, and bring a recipe to the table.**

BeMyGuest is a community-based social dining and recipe-sharing application designed for students, individuals who are new to a community, and anyone interested in cooking, cultural exchange, and meeting new people.

Developed for INFO 490 — Project 2.

## Team Members

- Em Bensinger
- Chu-Yun Hwang
- Karen Huang
- Ranjana Rajagopalan

## Application Features

### User Authentication

- Account registration, login, and logout.
- Google OAuth integration through Django Allauth.
- Authenticated access to personal profiles and content management.
- Ownership-based authorization for modifying and deleting user-created content.

### Personalized User Profiles

- Personal information and contact email.
- Dietary preferences and allergy information.
- Searchable allergy tags using a shared database vocabulary.
- Saved preferences that can be incorporated into gathering searches.
- Display of host and guest community ratings.

### Recipe Sharing

- Browse community recipes.
- Create recipes with ingredients, cooking instructions, preparation time, cooking time, servings, and difficulty.
- Upload optional recipe photographs.
- Specify dietary tags and potential allergens.
- View and delete personally created recipes.

### Meal Gatherings

- Create and browse community meal gatherings.
- Specify event details, cuisine, date, location, and guest capacity.
- Associate existing recipes with gatherings.
- Automatically populate meal information from a related recipe.
- Attach geographical coordinates using browser location services.
- View, edit, cancel, and delete personally hosted gatherings.

### Gathering Discovery

- AI-powered natural-language semantic search.
- Filtering by written location, dietary requirements, and declared allergens.
- Geographic filtering within 5, 10, or 25 miles.
- Distance calculations using the Haversine formula.
- Distance labels and proximity-based ordering when geographic filtering is enabled.

### Invitations

- Request to join a meal gathering.
- View outgoing requests through the Invitations Dashboard.
- Demonstrate invitation acceptance and rejection using sample invitations.

The current invitation workflow uses browser-side localStorage. Cross-account request synchronization and database-backed host approval are future improvements.

## Technology Stack

- Python
- Django 5.2
- SQLite
- HTML and CSS
- Vanilla JavaScript
- Django Allauth
- Google OAuth
- Pillow
- PyTorch
- Hugging Face Transformers
- Sentence Transformers

## AI Integration

BeMyGuest incorporates two locally running AI models.

### Semantic Gathering Search

Model: `sentence-transformers/all-MiniLM-L6-v2`

Gathering titles, descriptions, cuisine types, meal names, and meal descriptions are converted into numerical embeddings and stored in the database.

When a user enters a natural-language query, the application generates a query embedding and compares it against stored gathering embeddings using cosine similarity.

The application ranks gatherings according to semantic relevance. When geographic filtering is enabled, the final results are ordered by distance.

If semantic search is unavailable, the application supports traditional keyword search as a fallback.

### AI-Assisted Dietary and Allergen Suggestions

Model: `Qwen/Qwen2.5-3B-Instruct`

Users can request dietary and allergen suggestions when creating recipes.

The ingredient list is submitted to a Django endpoint, which communicates with the local language model. The model generates structured JSON containing a suggested dietary classification and potential allergens.

The application performs additional validation and rule-based checks, including verifying ingredient evidence. Users can review and modify the suggested information before publishing.

These suggestions are advisory and do not guarantee food safety or the absence of allergens.

Both AI models run locally and do not require a paid external AI API.

## Installation and Setup

### 1. Clone the repository

    git clone https://github.com/raranj/2_BeMyGuest.git
    cd 2_BeMyGuest

Python 3.12 is recommended.

### 2. Create a virtual environment

macOS or Linux:

    python3.12 -m venv .venv
    source .venv/bin/activate

Windows PowerShell:

    py -3.12 -m venv .venv
    .\.venv\Scripts\Activate.ps1

### 3. Install dependencies

    python -m pip install --upgrade pip
    python -m pip install -r requirements.txt

### 4. Configure environment variables

Copy `.env.example` to `.env` in the project root.

Generate a Django secret key:

    python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

Set the generated value in `.env`:

    DJANGO_SECRET_KEY=your-generated-secret-key

Google OAuth credentials are optional for standard username/password authentication.

Do not commit the actual `.env` file or private credentials to GitHub.

### 5. Configure the database

Ensure that the `data` directory exists.

Run the database migrations:

    python manage.py migrate

The repository includes a demonstration SQLite database. Running migrations ensures that its database schema is compatible with the application.

### 6. Prepare the AI models

Prepare the MiniLM search model and generate gathering embeddings:

    python manage.py backfill_gathering_embeddings

Prepare the local Qwen recipe suggestion model:

    python manage.py prepare_recipe_model

An internet connection is required for the initial model downloads.

The Qwen model requires approximately 6.2 GB of download storage, as well as sufficient available memory to run locally.

The model weights are intentionally excluded from GitHub.

The first AI request may take longer because the model must be loaded into memory.

### 7. Create an administrator account

    python manage.py createsuperuser

### 8. Run the application

    python manage.py runserver

Open:

http://127.0.0.1:8000/

Users can create accounts through the Sign Up page or log in using an existing account.

### 9. Optional Google OAuth setup

To enable Google authentication, configure an OAuth web application through Google Cloud Console.

Add the following authorized redirect URI for local development:

    http://127.0.0.1:8000/accounts/google/login/callback/

Add the corresponding OAuth credentials to `.env`:

    GOOGLE_CLIENT_ID=your-client-id
    GOOGLE_CLIENT_SECRET=your-client-secret

Depending on the OAuth application configuration, users may need to be registered as test users.

## AI Evaluation and Analytics

BeMyGuest includes a custom AI evaluation dashboard accessible to authenticated superusers.

Dashboard URL:

http://127.0.0.1:8000/admin/dashboard/

The dashboard reports:

- Match accuracy.
- Median response latency.
- 95th-percentile response latency.
- Dietary classification accuracy.
- Allergen prediction accuracy.
- Failed and fallback requests.

To generate the evaluation report locally:

    python manage.py evaluate_ai --settings=bemyguest.settings.benchmark

To additionally generate poster charts and a Markdown summary:

    python manage.py evaluate_ai --settings=bemyguest.settings.benchmark --poster-dir docs/evaluation

The evaluation uses an isolated in-memory SQLite database and does not modify the main application database.

### Recorded Evaluation Results

Each AI feature was evaluated using 12 curated, hand-labeled test cases.

| Feature | Match Accuracy | Median Response Latency |
|---|---:|---:|
| Semantic gathering search | 100% (12/12) | 11.8 ms |
| Dietary and allergen suggestions | 41.7% (5/12) | 9,552.1 ms |

Search accuracy measures whether the first-ranked gathering was relevant. Recipe suggestion accuracy requires both the dietary tag and complete allergen set to match the expected result.

These results describe performance on the small evaluation dataset and are not guarantees of real-world accuracy.

Additional results and charts are available in [docs/evaluation/summary.md](docs/evaluation/summary.md).

## Application Pages and Endpoints

| URL | Description |
|---|---|
| `/` | Homepage |
| `/accounts/login/` | Login |
| `/accounts/signup/` | Account registration |
| `/accounts/logout/` | Logout |
| `/user/` | Personal profile |
| `/user/allergies/` | Allergy autocomplete JSON endpoint |
| `/recipes/` | Community recipe collection |
| `/recipes/mine/` | Personal recipe collection |
| `/recipes/create/` | Create a recipe |
| `/recipes/suggestions/` | AI recipe suggestion JSON endpoint |
| `/recipes/<id>/` | Recipe details |
| `/posts/` | Community gatherings and search |
| `/posts/create/` | Create a gathering |
| `/posts/mine/` | Personally hosted gatherings |
| `/posts/<id>/` | Gathering details |
| `/invitations/` | Invitations Dashboard |
| `/admin/` | Django administration |
| `/admin/dashboard/` | AI evaluation dashboard |

## Project Structure

    2_BeMyGuest/
    ├── bemyguest/
    │   ├── settings/
    │   ├── templates/
    │   ├── ui-ux/
    │   └── urls.py
    ├── features/
    │   ├── users/
    │   ├── recipes/
    │   ├── posts/
    │   ├── invitations/
    │   └── dashboard/
    ├── data/
    ├── media/
    ├── docs/
    ├── manage.py
    ├── requirements.txt
    ├── .env.example
    ├── .gitignore
    └── README.md

## Django Implementation

The application uses Django's model-template-view architecture.

Important Django features include:

- Models and database migrations.
- Object-relational mapping.
- ModelForms and server-side form validation.
- Foreign-key, one-to-one, and many-to-many relationships.
- User authentication and session management.
- Ownership-based authorization.
- CSRF protection.
- Template inheritance.
- Static files and uploaded media.
- JSON API endpoints.
- Django Admin.
- Custom management commands.
- Custom administrative views.
- Automated testing.

## Testing

Run Django's system checks:

    python manage.py check

Check for missing migrations:

    python manage.py makemigrations --check --dry-run

Run the automated test suite:

    python manage.py test

Manual functional testing should also cover registration, login, recipe creation, AI suggestions, gathering creation, semantic search, geographic filtering, and gathering management.

## Known Limitations and Future Improvements

- Invitation requests currently use browser-side storage rather than database-backed communication between accounts.
- AI-generated dietary and allergen suggestions require user review.
- Geographic filtering requires browser location permission.
- Older gatherings without geographical coordinates do not appear in distance-filtered results.
- Hosts can currently attach their present location rather than select a remote venue.
- Community ratings can be displayed, but automated review collection and rating aggregation are not implemented.
- Google OAuth requires separate credential configuration.
- The provided development setup is intended for local execution. Production deployment requires additional security and hosting configuration.

## Conclusion

BeMyGuest combines personalized meal discovery, community recipe sharing, social meal gatherings, geographic filtering, and locally hosted AI features in a Django web application. Its goal is to reduce barriers to meeting new people and encourage meaningful connections through food.