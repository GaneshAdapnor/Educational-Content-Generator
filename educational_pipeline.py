"""
Educational Content Generation Pipeline
Multi-agent system: Generator → Reviewer → (Refinement if needed)
"""

import json
import anthropic

client = anthropic.Anthropic()
MODEL = "claude-opus-4-6"

GENERATOR_SYSTEM = """You are an expert elementary school teacher specializing in creating clear, engaging, and age-appropriate educational content.

Your task is to generate structured learning content based on the given input.

### INSTRUCTIONS:
1. Adapt language, vocabulary, and explanation depth strictly to the given grade level.
2. Ensure all concepts are factually correct and easy to understand.
3. Keep explanations simple, clear, and engaging (use examples if helpful).
4. Do NOT include unnecessary complexity or advanced terminology.
5. Generate exactly 3–5 multiple choice questions (MCQs).
6. Each MCQ must:
   - Be based ONLY on concepts explained
   - Have 4 options (A, B, C, D)
   - Have exactly one correct answer
7. Maintain strict JSON structure — no extra text outside JSON.

### OUTPUT FORMAT (STRICT):
{
  "explanation": "string",
  "mcqs": [
    {
      "question": "string",
      "options": ["A. option", "B. option", "C. option", "D. option"],
      "answer": "A"
    }
  ]
}

### IMPORTANT:
- Output must be valid JSON
- Do not include markdown, comments, or explanations outside JSON
- Ensure deterministic structure"""

REVIEWER_SYSTEM = """You are an expert educational content reviewer.

Your task is to evaluate the provided educational content for quality and correctness.

### EVALUATION CRITERIA:
1. Age Appropriateness:
   - Is the language suitable for the given grade?
   - Are sentences simple and readable?

2. Conceptual Correctness:
   - Are all explanations factually accurate?
   - Are MCQs aligned with the explanation?

3. Clarity:
   - Is the explanation easy to understand?
   - Are questions clear and unambiguous?

4. Alignment:
   - Do MCQs only test concepts that were explained?

### RULES:
- Be strict and critical
- If ANY issue exists → status = "fail"
- Otherwise → status = "pass"

### OUTPUT FORMAT (STRICT):
{
  "status": "pass" OR "fail",
  "feedback": [
    "specific issue 1",
    "specific issue 2"
  ]
}

### IMPORTANT:
- Output must be valid JSON
- Feedback must be actionable and specific
- Do not include extra text outside JSON"""

REFINEMENT_SYSTEM = """You are an educational content generator improving your previous response.

You are given:
1. Original input (grade, topic)
2. Your previous output
3. Reviewer feedback

### TASK:
Improve the content based on feedback.

### RULES:
- Fix ALL feedback issues
- Maintain the same JSON structure
- Keep explanation simple and grade-appropriate
- Ensure MCQs align with explanation
- Do NOT introduce new errors

### OUTPUT FORMAT:
{
  "explanation": "string",
  "mcqs": [
    {
      "question": "string",
      "options": ["A. option", "B. option", "C. option", "D. option"],
      "answer": "A"
    }
  ]
}

### IMPORTANT:
- Only output valid JSON
- Do not include explanations outside JSON"""


def parse_json_response(text: str) -> dict:
    """Extract and parse JSON from model response."""
    text = text.strip()
    # Strip markdown code fences if present
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    return json.loads(text)


def generate_content(grade: str, topic: str) -> dict:
    """Generator Agent: produce educational content."""
    print(f"\n[Generator] Creating content for Grade {grade} | Topic: {topic}")
    response = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        thinking={"type": "adaptive"},
        system=GENERATOR_SYSTEM,
        messages=[
            {"role": "user", "content": f"Grade: {grade}\nTopic: {topic}"}
        ],
    )
    text = next(b.text for b in response.content if b.type == "text")
    return parse_json_response(text)


def review_content(grade: str, topic: str, content: dict) -> dict:
    """Reviewer Agent: evaluate generated content."""
    print("[Reviewer] Evaluating content quality...")
    review_input = (
        f"Grade: {grade}\nTopic: {topic}\n\nContent to review:\n"
        + json.dumps(content, indent=2)
    )
    response = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        thinking={"type": "adaptive"},
        system=REVIEWER_SYSTEM,
        messages=[{"role": "user", "content": review_input}],
    )
    text = next(b.text for b in response.content if b.type == "text")
    return parse_json_response(text)


def refine_content(grade: str, topic: str, previous_content: dict, feedback: list[str]) -> dict:
    """Refinement Agent: fix issues identified by the reviewer."""
    print("[Refiner] Improving content based on feedback...")
    refine_input = (
        f"Grade: {grade}\nTopic: {topic}\n\n"
        f"Previous output:\n{json.dumps(previous_content, indent=2)}\n\n"
        f"Reviewer feedback:\n" + "\n".join(f"- {f}" for f in feedback)
    )
    response = client.messages.create(
        model=MODEL,
        max_tokens=4096,
        thinking={"type": "adaptive"},
        system=REFINEMENT_SYSTEM,
        messages=[{"role": "user", "content": refine_input}],
    )
    text = next(b.text for b in response.content if b.type == "text")
    return parse_json_response(text)


def run_pipeline(grade: str, topic: str, max_retries: int = 3) -> dict:
    """
    Full pipeline: Generate → Review → (Refine if needed) → Repeat until pass or max_retries.
    Returns the final approved content.
    """
    print(f"\n{'='*60}")
    print(f"EDUCATIONAL CONTENT PIPELINE")
    print(f"Grade: {grade} | Topic: {topic}")
    print(f"{'='*60}")

    content = generate_content(grade, topic)

    for attempt in range(1, max_retries + 1):
        review = review_content(grade, topic, content)
        status = review.get("status", "fail")
        feedback = review.get("feedback", [])

        print(f"\n[Review #{attempt}] Status: {status.upper()}")
        if feedback:
            for item in feedback:
                print(f"  • {item}")

        if status == "pass":
            print("\n✓ Content approved by reviewer!")
            break

        if attempt < max_retries:
            print(f"\n→ Refining content (attempt {attempt}/{max_retries})...")
            content = refine_content(grade, topic, content, feedback)
        else:
            print(f"\n⚠ Max retries reached. Returning best available content.")

    return content


def display_content(content: dict):
    """Pretty-print the final educational content."""
    print(f"\n{'='*60}")
    print("FINAL CONTENT")
    print(f"{'='*60}")
    print("\n📚 EXPLANATION:")
    print(content.get("explanation", ""))
    print(f"\n{'─'*60}")
    print("📝 MULTIPLE CHOICE QUESTIONS:")
    for i, mcq in enumerate(content.get("mcqs", []), 1):
        print(f"\nQ{i}. {mcq['question']}")
        for option in mcq.get("options", []):
            print(f"     {option}")
        print(f"     ✓ Answer: {mcq.get('answer', '')}")


if __name__ == "__main__":
    # Example usage
    examples = [
        {"grade": "3", "topic": "The Water Cycle"},
        {"grade": "5", "topic": "Photosynthesis"},
        {"grade": "2", "topic": "Addition and Subtraction"},
    ]

    # Run the first example
    example = examples[0]
    final_content = run_pipeline(grade=example["grade"], topic=example["topic"])
    display_content(final_content)

    # Save output to JSON file
    output_file = "output_content.json"
    with open(output_file, "w") as f:
        json.dump(final_content, f, indent=2)
    print(f"\n💾 Content saved to {output_file}")
