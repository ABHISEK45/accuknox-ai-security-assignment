# Assignment 3

## Project I'm proud of

**AI Sales Agent:** https://github.com/ABHISEK45/Ai-Sales-Agent

A conversational sales agent (FastAPI + Gemini function calling) for a real-estate project. It answers questions in English, Hindi and Hinglish, qualifies the lead step by step during a natural conversation, books site visits through a tool, and produces structured lead analytics at the end.

## Why it's hard

1. The model decides which tool to call and with what arguments, so its output cannot be trusted: the agent ignores fields the model invents, returns a safe "failed" result for unknown tools, and caps tool-calling at 3 rounds so it can never loop forever.
2. Lead data has to be collected from free-form, mixed-language chat instead of a fixed form, while the conversation state stays correct across many turns and multiple tool calls in a single reply.
3. LLM output is non-deterministic, so I tested the agent loop with mocked model responses (tool chains, unavailable slots, unknown tools, API errors mid-loop with rollback) to make its behaviour predictable.
