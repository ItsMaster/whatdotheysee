# WhatDoTheySee
[Try the app](https://whatdotheysee.vercel.app/)

Video Demo: https://youtu.be/kSVFwNsB480

<img width="1833" height="975" alt="image" src="https://github.com/user-attachments/assets/8e73180d-6429-4369-9b11-36face77ea63" />

Enter a business name and website to check where the site appears on Google and Brave. Narrow the search by country or state, check whether contact details appear in results, and compare AI citations when available.

Expand a site to see the pages behind its rankings. Each engine counts once toward top-three and top-ten appearances. Rankings measure visibility for your search. Traffic and audience size remain unknown.
Explore the fictional sample report without using your allowance of five live searches per browser and network every 24 hours.

## Why compare sources?

When someone searches for a business by name, the first result could be a directory, a local guide or the business’s own website. An AI answer might cite a different source altogether. WhatDoTheySee Lite puts those results side by side in a single report. You can open the hosted app and explore it without creating an account.

## Checking a business

1. Enter the business name and its website. The name tells the app what to search for, and the website identifies which results belong to the business.
2. Choose a country or state if location matters. A location can help distinguish businesses that share a name.
3. Optionally enter a public phone number or email address to check for matches in the returned results.
4. Enable the AI comparison if available. Review the cited sources alongside the search rankings.

Each browser and network has a limit of five live searches in a rolling 24-hour period. People on the same network may share that limit. The sample report uses fictional data and consumes no searches.

A report captures one search under the selected conditions. Rankings can change, and a missing contact detail may still appear on the underlying page. The report cannot tell you how many people saw a result, clicked it, or became customers.

## How it works

I built the application with Python, Flask and PostgreSQL. Flask handles the search form and validates the inputs. The app then checks the usage limit, requests results from the configured providers, and groups the returned pages by website for comparison.

I kept the search logic separate from the Flask routes so the sample report and live searches could use the same comparison function. That also makes it possible to test ranking rules with fixed results, even when external services are unavailable.

PostgreSQL stores usage records and cached Google results in separate tables. The usage records support the 24-hour limit.

## Project files

| Path | Purpose |
| --- | --- |
| [app.py](app.py) | Defines the Flask routes, validates form inputs, checks usage limits and prepares reports. |
| [search.py](search.py) | Queries search and AI providers, processes URLs, and compares rankings and citations by domain. |
| [schema.sql](schema.sql) | Defines the `lite_usage` and `lite_cache` tables and their indexes. |
| [templates/](templates/) | Contains the HTML templates for the search form, sample report and privacy page. |
| [static/](static/) | Contains the frontend assets for styling and interaction. |
| [test_app.py](test_app.py) | Tests input validation, rankings, contact matches, citations, quotas and provider failures. |
| [requirements.txt](requirements.txt) | Lists the Python dependencies. |
| [vercel.json](vercel.json) | Configures deployment on Vercel. |

# Submission Section

### AI Assistance Disclosure

I used OpenAI Codex throughout the development of this project for assistance with implementation as this project grew much more vast than I could've made it on my own in limited time. It took me weeks before even the initial commit to come up with the whole plan and what looked like most suited architecture and tools.

I conceived the project, its concept idea, prepared its initial specifications/architecture, defined its functionality, directed its exact visual designs, selected technologies, configured external services, tested the application and made product decisions throughout development. I used a rather iterative development process, reviewing results, identifying problems and directing revisions.

Codex assisted with several portions of the code implementation- including the Flask backend, PostgreSQL integration, animations on frontend, automated tests.

This course actually helped me to build my fundamentals, figure out what actually goes underhood by knowing the working, all the way from low level languages to higher level languages which helped me to not only become better with programming but even more at developing actual piece of software.
