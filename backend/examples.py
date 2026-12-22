"""Original, self-contained starter lessons. No network required."""

LESSONS = {
    "Binary search": (
        "Computer science",
        "Search a sorted list by halving the remaining range.",
        """**How do you find 23 among thousands of sorted numbers?** Start in the middle. If the middle value is smaller than 23, every value to its left is too small as well. Keep the right half and repeat.

#### Trace the search

Look for **23** in `[2, 5, 8, 12, 17, 23, 42]`.

| Step | Search range | Middle | Decision |
|---|---|---|---|
| 1 | 0–6 | 12 | Discard indices 0–3 |
| 2 | 4–6 | 23 | Found at index 5 |

#### Implement it

```python
def find(values, target):
    lo, hi = 0, len(values) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if values[mid] == target:
            return mid
        if values[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1
    return -1
```

**Why it terminates** · Each update excludes the element you just checked. When the range is empty, the target cannot be present.""",
        "Binary search keeps the half that could contain the target. It takes logarithmic time on a sorted array and constant extra space in the iterative version.",
        "- Check the sort order first.\n- Move past the midpoint to guarantee progress.\n- With duplicates, this version returns any matching index.",
        [
            (
                "Which condition makes it safe to discard half of this array?",
                "B",
                [
                    "All values are unique",
                    "The array is sorted",
                    "The length is even",
                    "There are no negative values",
                ],
            ),
            (
                "How many candidates remain after one unsuccessful midpoint check on 15 sorted items?",
                "7",
            ),
            ("What is the worst-case time complexity on a sorted array?", "O(log n)"),
            ("Why advance lo to mid + 1?", "Exclude the checked midpoint and guarantee progress."),
        ],
    ),
    "Spaced repetition": (
        "Cognitive science",
        "Use retrieval and timing to remember more.",
        """**Reading a fact can make it familiar. Recalling it takes a different kind of effort.** Close your notes and try to reconstruct the answer before looking back.

#### Build a review rhythm

Write one precise question per idea. On the first day, try to answer from memory. Check the answer, correct the gaps and schedule another attempt. With successful recalls, gradually increase the time between attempts.

#### A concrete example

After learning a definition on Monday, test it on Tuesday. If it comes back easily, try Friday, then the following Friday. If you miss it, study the missing part and retry sooner.

**Avoid a common trap** · A cue like “Chapter 3” is too broad. Ask “Which step of this process needs oxygen?” instead.""",
        "Space study sessions across days. Try to recall first, check your answer and adjust the next interval to your performance.",
        "- One idea per card.\n- Try before revealing.\n- Shorten the gap after a miss.",
        [
            (
                "What should happen before revealing an answer?",
                "A",
                ["Try to recall it", "Copy it", "Change the subject", "Read all the notes"],
            ),
            (
                "How should the interval change after repeated successful recall?",
                "Increase the interval.",
            ),
            ("Why use a narrow question?", "Test one idea at a time."),
        ],
    ),
    "Opportunity cost": (
        "Economics",
        "Identify what a choice really costs.",
        """**You have one free hour.** You could tutor for $20, complete a practice exam worth $15 to you or take a walk you value at $10.

#### Compare the alternatives

If you take the exam, your opportunity cost is the **$20** you could have earned tutoring. You cannot do both alternatives during that hour, so adding their values would overstate the cost.

#### Separate sunk costs

Suppose you already paid a nonrefundable fee for the exam. That money cannot be recovered by changing your choice. Compare future benefits and costs from this point forward.""",
        "Opportunity cost is the value of the best alternative you give up when making a decision.",
        "- Compare feasible choices.\n- Count the next best option once.\n- Exclude unrecoverable past costs.",
        [
            (
                "If you tutor in the example, what is the opportunity cost?",
                "C",
                ["$0", "$10", "$15", "$25"],
            ),
            ("Which alternative determines opportunity cost?", "The next best alternative."),
            ("What is an unrecoverable past expense called?", "Sunk cost"),
        ],
    ),
}


def material(title):
    _, _, explanation, summary, points, questions = LESSONS[title]
    quiz = []
    for question, answer, *choices in questions:
        item = {"type": "short", "question": question, "answer": answer}
        if choices:
            item.update(type="mcq", options=dict(zip("ABCD", choices[0], strict=True)))
        quiz.append(item)
    return {"explanation": explanation, "summary": summary, "important_points": points, "quiz": quiz}


def black_holes():
    """Prepared tutorial independent of the three existing demo lessons."""
    return {
        "explanation": """A black hole is a region of space where gravity is so strong that even light cannot escape once it crosses the event horizon.

**Where is the boundary?**

Imagine a probe sending flashes toward Earth. A flash sent outward from just outside the event horizon can reach a distant observer. A flash sent from inside cannot. The event horizon is the boundary between those possibilities.

**Why do pictures show a bright ring?**

Gas orbiting outside the horizon can heat up and glow. This swirling material is called an accretion disk. Its light can reach us because it comes from outside the horizon.

[Explore NASA’s diagram of a black hole](https://science.nasa.gov/universe/black-holes/anatomy/)""",
        "summary": "The event horizon marks the point of no escape. Hot material outside it can still emit light we can see.",
        "important_points": "- Light cannot escape from inside the event horizon.\n- Gas outside it can form a bright accretion disk.\n- A black hole can exist without a visible disk.",
        "quiz": [
            {
                "type": "mcq",
                "question": "Which boundary marks the point beyond which light cannot escape?",
                "options": {
                    "A": "Accretion disk",
                    "B": "Event horizon",
                    "C": "Outer edge of the galaxy",
                    "D": "Orbit of the nearest star",
                },
                "answer": "B",
            },
            {
                "type": "short",
                "question": "What is the spinning disk of gas around a black hole called?",
                "answer": "Accretion disk",
            },
            {
                "type": "short",
                "question": "Can a light signal sent from inside the event horizon reach Earth outside it?",
                "answer": "No",
            },
        ],
    }
