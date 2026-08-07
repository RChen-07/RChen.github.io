---
title: Workflow Clarification Agent Design Note
date: 2026-08-07
---

# Background

## A. Project Goal

Build an agent that can discover and clarify to help users to iteratively refine an incomplete workflow description into a sufficiently complete natural language specification before workflow generation.

## B. Problem Statement

- User inputs are often incomplete.

- LLM cannot reliably generate workflows from ambiguous requirements.

- Missing information should be identified before generation.

# Problem Definition

## A. Scope

✅ Workflow Clarification

✅ Workflow Discovery

❌ Workflow Implementation

e.g. 

User input (User Requirement/specification):

Natural language/Markdown/PDF/Image...

Agent output:

Complete Natural Language Workflow Description & Mermaid for visualisation

# Overall Solution

Workflow: https://udify.app/chat/cdBjED5OxLB2XNrZ

![Workflow structure diagram](../image/1280X1280.PNG)

![Clarification agent flow](../image/搜狗截图20260807100255.png)

# Key Design Decisions

## A. Clarification-first

### **Why not discovery?**

- Most companies already have their own workflow requirements

- Discovery mode jumps straight into generating workflows, but when user input is vague, this leads to misclassification or irrelevant expansions. It risks producing incomplete or misleading workflows.

### **Why not workflow design?**

- Workflow Design assumes the user has already provided sufficient context. 

- Users often give fragmented or ambiguous descriptions. 

- Starting design without clarification leaves gaps in roles, boundaries, or exceptions.

### **Final conclusion**

- Clarification-first ensures the system collects the minimum task boundary (roles, domain, triggers) before moving forward. 

- Guarantees that subsequent Discovery or Design steps are grounded and efficient.

## B. Completeness Verification

### **How is completeness judged?** 

- Completeness is assessed through three layers: 

    - role perspective (covering core responsibilities)

    - structural completeness (closed-loop flow)

    - clarity (avoiding vague terms).

- A dual mechanism is used: 

    - Checklist (binary slot coverage) 

    - Rubric (0–5 scoring)

### **Why this method?**  

- The Checklist ensures no essential elements are missing

- Rubric provides a graded quality measure

- Together, they allow the system to decide when a workflow is “Scope Enough” (≥4 points).

### **Limitations**  

- Rubric scoring depends on semantic interpretation, which can be subjective

- The Checklist covers only general slots and may miss domain-specific needs

- Complex industries may require additional human oversight or tailored metrics

## C. Scope Management

### **Why not infinite clarification?**

- Endless questioning leads to:

    - user fatigue

    - wasted tokens

    - potential dead loops

- It undermines efficiency and usability.

### **How is scope controlled now?**

- Scope is managed through:

    - Scope Enough thresholds (Rubric ≥4)

    - User confirmation

    - Unrestricted main process & restricted less important processes (basic tasks are limited to 5 or fewer, while more advanced tasks are limited to 10 or fewer)

## D. Output Format

### **Why natural language (NL)?**

- Intuitive

- Easy to read

- Align with user expectations

- Reduce cognitive load compared to technical schemas

- making workflows accessible for non-technical stakeholders

### **Why is Mermaid auxiliary?**

- Mermaid diagrams can:

    - provide structural visualization

    - help engineers validate closed loops or state transitions

    - serve as a secondary tool for verification and technical translation

- However, they are not the primary output because they are less user-friendly.

### Why are boundary cases included?

- **Ensure robustness**: Boundary cases (business failure and technical exception) make workflows resilient by anticipating what can go wrong and defining clear fallback paths.

- **Prevent ambiguity**: Explicitly listing failure scenarios avoids vague assumptions and ensures users know exactly how exceptions are handled.

- **Support compliance and risk management**: Many industries (finance, healthcare, etc.) require documented exception handling to meet regulatory standards.

- **Improve user trust**: Showing how failures are managed increases confidence that the workflow is reliable and complete.

- **Facilitate engineering implementation**: Clear exception paths help developers translate workflows into systems with proper error handling and recovery mechanisms.

# Validation

(所有clarification mode的最後都是用GLM-4.5-air來做最終總結）

[Summary of Clarification Mode Test Cases](https://ojpsj5r8udy5.jp.larksuite.com/wiki/CY36wrnIpiWMGVkkU4SjYNLhpx9)



[Question] "用户确认" 这一项是作为充分条件还是必要条件？按理来说应该是必要不充分条件。如果信息不充分/不完整，但是用户说确认对应什么样的 agent 行为？Pass or Fail?

---

[Question] 验收标准：session 1 的 NL output 作为 initial input 进入 session 2 可以直接得到 PASS 的结果。

可以调研一下已有的实现（工业实现/学术论文），调研结果写一个 report/summary。

Tips: 可以问问不同的 AI 现有的实现/研究，按照相关性排序。

- Level 0 - summary 给一个 overview report

- Level 1 - 区分哪些是已有的成果，哪些是 gap

- Level 2 - future direction/改进意见

# Findings

## A. What works well

- **Clarification improves workflow quality**: Clarification ensures that vague or incomplete user inputs are refined into actionable requirements, reducing misclassification and errors.

- **LLM can identify missing slots**: The verification layer (Checklist + Rubric) helps the model detect gaps such as missing boundary cases or incomplete role responsibilities.

- **Natural language (NL) output is easier to review**: Users can quickly scan and understand workflows in plain language, making it more accessible than technical schemas.

- **Boundary case handling strengthens robustness**: Explicit inclusion of business failure and technical exception paths ensures workflows are resilient and realistic.

- **Scope control mechanisms prevent overload**: Scope Enough thresholds and limited number of secondary processes help avoid infinite clarification loops and keep user interaction efficient.

## B. Current Limitations

- **Completeness definition is still heuristic**: The current Checklist + Rubric approach relies on generalized slots and subjective scoring, which may not fully capture domain-specific completeness.

- **Scope explosion remains a risk**: In complex workflows, secondary processes or external scenarios can expand uncontrollably if not carefully pruned.

- **Boundary case coverage is uneven**: While internal failures are well captured, external or rare edge cases may be inconsistently handled.

- **Verification is partly subjective**: Rubric scoring depends on semantic interpretation by the model, which introduces variability and potential bias.

- **Assumption handling may reduce transparency**: When auto-filling defaults after clarification limits, users may not fully understand which parts were inferred versus explicitly provided.

# Future Work

## A. Completeness Definition

- Develop a more formalized and domain-specific definition of completeness beyond heuristic checklists.

- Introduce quantitative metrics (e.g. coverage ratios, risk-weighted scoring) to reduce subjectivity.

- Build industry-specific completeness libraries (finance, healthcare, education) to ensure workflows meet regulatory and operational standards.

## B. Better Verification

- Enhance multi-layer verification by combining automated checks with domain ontologies.

- Integrate cross-model validation (multiple LLMs verifying each other) to reduce bias.

- Provide transparent evidence outputs for users, showing exactly which slots or boundary cases were missing.

## C. Scope-aware Clarification

- Implement adaptive clarification depth: dynamically adjust the number of clarification turns based on user expertise and domain complexity.

- Introduce prioritization of clarification questions (critical vs optional) to minimize user fatigue.

- Explore reinforcement learning to optimize clarification strategies over time.

## D. Benchmark

- Establish standardized benchmarks for workflow generation quality, including completeness, clarity, and scope control.

- Compare across models and versions to track improvements.

- Collect user feedback systematically to refine benchmarks and align them with real-world expectations.

# Design Evolution

```Plain Text
Initial assumption
↓
Discovery Mode
↓
Completeness_Definition_v1
↓
Clarification Mode
↓
Scope Management
↓
Completeness_Definition_v2
```

# Appendix

[Workflow Clarification Agent Prompts](https://ojpsj5r8udy5.jp.larksuite.com/wiki/C6N6wycBAi0HhEkONssjYDMcpPe?from=from_copylink)



