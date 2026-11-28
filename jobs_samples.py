# -*- coding: utf-8 -*-
"""Built-in test job postings for Career Sandbox self-tests.

Paraphrased from public LinkedIn listings; not verbatim copies.
"""

TEST_RESUME = (
    "Sample candidate archive for product self-test. This is not a real person.\n"
    "Name: Test Candidate\n"
    "Experience: four years building backend services in Python; shipped an internal "
    "question-answering assistant over company documents, with checks for groundedness "
    "and refusal; worked on API integrations, monitoring, and cost and latency tradeoffs "
    "for LLM features.\n"
    "Education: Bachelor of Science in Computer Science.\n"
    "The archive does not include employer names, headcount, revenue, or other unstated "
    "metrics. Do not invent them."
)

TEST_JOBS = [
    {
        "id": "tx-hhs-ai-engineer",
        "title": "AI Engineer",
        "company": "Texas Health and Human Services",
        "location": "Austin, Texas (onsite)",
        "source_url": "https://www.linkedin.com/jobs/view/ai-engineer-at-texas-health-and-human-services-4452679227",
        "jd": """Job title: AI Engineer
Company: Texas Health and Human Services
Location: Austin, Texas (onsite)

The CTO team is hiring an AI Engineer to design and implement enterprise AI services that support agency modernization. The work includes building AI agents and orchestration workflows, reusable AI services, prompt management, secure API integrations, and automation on approved cloud platforms, primarily with Python.

You will also design secure data ingestion and RAG pipelines: embeddings, vector stores, semantic search, metadata, and access-controlled agency data. A smaller but important part of the role is evaluating model and agent behavior—prompt quality, retrieval, guardrails, auditability, reliability, privacy, and accessibility—and writing clear technical documentation, architecture notes, and runbooks.

Requirements include strong Python and object-oriented design; familiarity with frameworks such as LangChain, LlamaIndex, or CrewAI; experience with Azure, AWS, or Google Cloud AI services; and knowledge of vector or graph databases (for example Pinecone, Chroma, pgvector, or Neo4j). The role also expects skill in building governed ETL/ELT pipelines, stateful agents with guardrails, and systematic evaluation of precision, recall, and safety. This is a hands-on engineering role under general supervision, with emphasis on maintainable, agency-owned systems rather than one-off prototypes.""",
    },
    {
        "id": "gap-ai-llm-engineer",
        "title": "AI/LLM Engineer",
        "company": "Gap International",
        "location": "Greater Philadelphia",
        "source_url": "https://www.linkedin.com/jobs/view/ai-llm-engineer-at-gap-international-4434035022",
        "jd": """Job title: AI/LLM Engineer
Company: Gap International
Location: Greater Philadelphia

We are looking for an AI/LLM Engineer to join a small research and development team building real-world AI applications. You will design and implement systems centered on large language models: fine-tuning, retrieval-augmented generation, prompt engineering, and autonomous agents, then integrate these capabilities into internal tools and digital products.

Responsibilities include leading architectural choices for reusable evaluation, optimization, and deployment frameworks; experimenting with tools such as Hugging Face, LangChain, OpenAI, Claude, and LLaMA; and shipping scalable LLM solutions in cloud or local environments, including containerized deployments when needed. You will also apply emerging NLP and generative-AI research to practical business problems and mentor other engineers.

Requirements: a Master’s degree in Computer Science, Engineering, or a related field (PhD preferred); candidates with a Master’s should have at least two years of relevant experience. You should be strong in Python and a deep-learning framework such as PyTorch or TensorFlow, comfortable with Git, and experienced deploying LLM applications with fine-tuning and prompt engineering. Familiarity with cloud AI APIs (OpenAI, AWS, Azure, or GCP), transformer architectures, and LLM evaluation metrics is expected, along with the ability to explain technical tradeoffs to non-technical stakeholders.""",
    },
    {
        "id": "amazon-alexa-mle",
        "title": "Machine Learning Engineer, Alexa AI",
        "company": "Amazon",
        "location": "Boston, MA",
        "source_url": "https://www.linkedin.com/jobs/view/machine-learning-engineer-alexa-ai-at-amazon-4443031573",
        "jd": """Job title: Machine Learning Engineer, Alexa AI
Company: Amazon
Location: Boston, MA

The Alexa AI team is hiring a Machine Learning Engineer to build capabilities for large language models, including fine-tuning, distillation, and LLM inference. You will work on an ML platform focused on LLM training, production deployment, and performance optimization, collaborating with Applied Scientists and other ML engineers, and using Amazon’s data and compute resources to accelerate generative AI development.

Responsibilities include investigating design approaches, prototyping new technology, evaluating technical feasibility, processing data and scaling models with scientists, and delivering production-quality software in an Agile/Scrum environment.

Basic qualifications: 3+ years of professional software development experience (excluding internships); 2+ years of experience designing or architecting new and existing systems, including reliability and scaling; experience with PyTorch or JAX; and a Bachelor’s degree or equivalent in Computer Science, Engineering, Mathematics, or a related field.

Preferred qualifications include production experience with PyTorch, JAX, vLLM, SGLang, TensorRT, or similar inference stacks; experience building large-model hosting platforms and optimizing inference; and experience developing or maintaining MLOps tools in a large organization.""",
    },
    {
        "id": "luma-pm-applied-research",
        "title": "Product Manager, Applied Research",
        "company": "Luma",
        "location": "San Francisco Bay Area",
        "source_url": "https://www.linkedin.com/jobs/view/product-manager-applied-research-at-luma-4432442664",
        "jd": """Job title: Product Manager, Applied Research
Company: Luma
Location: San Francisco Bay Area

Luma is hiring a Product Manager, Applied Research to sit between frontier research and core products (Canvas, Agents, and the model platform). As the company moves toward enterprise, sales-led growth, this role makes the research-to-product loop explicit and bidirectional: research priorities should be informed by customer needs, and shipped products should take full advantage of new model capabilities.

You will work inside the research process—shaping priorities, interpreting evaluation results, building prototypes yourself to test ideas, and deciding which research directions have the most commercial leverage. You will also bring market signals and customer feedback from enterprise and forward-deployed teams back into research planning, and define what “ready to ship” means for handing a research prototype to production.

This is a principal-level product role. The company is looking for someone with staff or principal PM experience who has bridged research and product at an AI lab or applied AI company, can read papers and evaluations, has shipped products that started as research, and has enough technical depth to prototype directly with models—writing prompts, testing hypotheses, and validating ideas before committing a full engineering team. The work spans multimodal understanding, generation, tool use, and agent capabilities, especially for enterprise needs in marketing, advertising, and entertainment.""",
    },
]
