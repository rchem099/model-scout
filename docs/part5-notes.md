# Part 5: n8n workflows

## What I learned

In this part I implemented 2 n8n workflows. The first one is an AI agent triggered by a question sent by the user. It uses the MCP server and the RAG we implemented in part 2 and part 3.

I tested the first workflow with three questions:

* « Quels modèles acceptent les PDF ? »
* « Compare les deux moins chers. »
* « Selon la documentation, comment Claude gère-t-il les images ? »

The first one called the MCP, the second one called the memory and the MCP, and the third one called the RAG, so the test was successful.

![Chat agent workflow](images/n8n-chat-workflow.png)

![Question 1: which models accept PDFs (MCP)](images/n8n-chat-q1-pdf.png)

![Question 2: compare the two cheapest (memory + MCP)](images/n8n-chat-q2-memory.png)

![Question 3: how Claude handles images (RAG)](images/n8n-chat-q3-rag.png)

While working on workflow 2, I've learned to implement a workflow that's automatically triggered every Monday at 9am. This workflow makes a weekly report by launching the pipeline we made in part 1, which takes data from Artificial Analysis and updates the table, and finally sends me an email about the changes that were made.

![Weekly report workflow](images/n8n-weekly-workflow.png)

![Weekly report email](images/n8n-weekly-email.png)
