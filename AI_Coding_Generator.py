import os
import warnings
from datetime import datetime, timezone

import streamlit as st
from crewai import LLM, Agent, Crew, Process, Task
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

# Gemini models are retired over time, so the model can be changed without editing code
MODEL = os.getenv("GEMINI_MODEL", "gemini/gemini-3.8-flash")

# Suppress warnings
warnings.filterwarnings("ignore")

# The tabs shown for a finished task, in the order the agents run
STAGES = ["Plan", "Code", "Bug report", "Review"]

# Connect to MongoDB, or return None so the app carries on without history
def initialize_mongodb(mongodb_uri):
    try:
        client = MongoClient(mongodb_uri, serverSelectionTimeoutMS=5000)
        client.admin.command("ping")  # MongoClient connects lazily, so check it really works
        return client["ai_coding_db"]["coding_tasks"]
    except Exception as e:
        st.warning(f"Could not connect to MongoDB, so tasks won't be saved: {e}")
        return None

# Initialize LLM
def initialize_llm(google_api_key):
    try:
        llm = LLM(
            model=MODEL,
            api_key=google_api_key,
            max_tokens=2000,
            temperature=0.7,
            top_p=0.95,
        )
        return llm
    except Exception as e:
        st.error(f"Error initializing CrewAI LLM: {e}")
        return None

# Define agents
def define_agents(llm):
    code_planner = Agent(
        role="Coding Project Planner",
        goal="Develop a detailed plan for coding tasks in any language, including requirements, steps, and potential challenges.",
        backstory="You are an expert software architect, skilled at breaking down complex coding problems into manageable steps and anticipating issues.",
        verbose=True,
        allow_delegation=False,
        llm=llm
    )

    code_developer = Agent(
        role="Multi-language Code Developer",
        goal="Write efficient, clean, and well-documented code in any specified programming language based on a given plan.",
        backstory="You are a highly versatile software engineer proficient in many programming languages. You excel at writing robust code and providing clear explanations.",
        verbose=True,
        allow_delegation=True,
        tools=[],
        llm=llm
    )

    code_debugger = Agent(
        role="Code Debugger and Refiner",
        goal="Identify and fix bugs in code, suggest improvements, and ensure code quality and correctness.",
        backstory="You are a meticulous debugger and code quality expert. You have a knack for finding subtle errors and optimizing code for performance and readability.",
        verbose=True,
        allow_delegation=False,
        tools=[],
        llm=llm
    )

    code_reviewer = Agent(
        role="Code Reviewer and Explainer",
        goal="Review generated code for correctness, adherence to best practices, and provide clear explanations of its functionality.",
        backstory="You are a seasoned code reviewer, ensuring high-quality, maintainable, and understandable code. You can articulate complex concepts simply.",
        verbose=True,
        allow_delegation=False,
        llm=llm
    )

    return code_planner, code_developer, code_debugger, code_reviewer

# Run the coding crew
def run_coding_crew(language, problem_description, llm):
    code_planner, code_developer, code_debugger, code_reviewer = define_agents(llm)

    planning_task = Task(
        description=(
            f"Create a detailed coding plan for a '{language}' program that {problem_description}. "
            "The plan should include: "
            "1. Problem breakdown and high-level logic. "
            "2. Required functions/classes. "
            "3. Input/Output specifications. "
            "4. Edge cases and error handling considerations. "
            "5. A step-by-step implementation strategy."
        ),
        agent=code_planner,
        expected_output=f"A comprehensive coding plan for a {language} program that addresses '{problem_description}'.",
    )

    development_task = Task(
        description=(
            f"Write the '{language}' code based on the provided plan to {problem_description}. "
            f"Ensure the code is well-commented, follows best practices for {language}, "
            "and handles specified edge cases. Do NOT include example usage or tests, just the main code structure."
        ),
        agent=code_developer,
        expected_output=f"The complete and well-commented '{language}' code for '{problem_description}'.",
        context=[planning_task]
    )

    debugging_task = Task(
        description=(
            f"Review the generated '{language}' code for any logical errors, syntax issues, or potential bugs. "
            "If bugs are found, suggest specific fixes and explain the reasoning. "
            "If the code looks correct, state that. Focus on correctness and robustness."
        ),
        agent=code_debugger,
        expected_output=f"A report detailing any identified bugs and proposed fixes for the '{language}' code, or confirmation of correctness.",
        context=[development_task]
    )

    review_task = Task(
        description=(
            f"Perform a final review of the '{language}' code and the debugging report. "
            "Provide a concise summary of the code's functionality, its strengths, "
            "and any remaining areas for improvement. Also, provide a simple example of how to use the code."
        ),
        agent=code_reviewer,
        expected_output=f"A final review and explanation of the '{language}' code, including usage example.",
        context=[development_task, debugging_task]
    )

    coding_crew = Crew(
        agents=[code_planner, code_developer, code_debugger, code_reviewer],
        tasks=[planning_task, development_task, debugging_task, review_task],
        process=Process.sequential,
        verbose=True
    )

    result = coding_crew.kickoff()
    # Every agent's work, not only the last one's
    return {stage: output.raw for stage, output in zip(STAGES, result.tasks_output)}

# Show a finished task, one tab per agent
def show_result(result):
    if isinstance(result, str):  # saved by an older version, which kept only the review
        st.write(result)
        return
    for tab, stage in zip(st.tabs(STAGES), STAGES):
        with tab:
            st.markdown(result.get(stage) or "Nothing was returned for this step.")

# Streamlit app
def main():
    st.set_page_config(page_title="AI Coding Agent", page_icon="💻")
    st.title("AI Coding Agent")
    st.write("Enter a programming language and problem description to generate, debug, and review code.")

    google_api_key = os.getenv("GOOGLE_API_KEY")
    if not google_api_key:
        st.error("GOOGLE_API_KEY is missing. Copy .env.example to .env, add your key and restart the app.")
        return

    mongodb_uri = os.getenv("MONGODB_URI")
    collection = initialize_mongodb(mongodb_uri) if mongodb_uri else None

    llm = initialize_llm(google_api_key)
    if not llm:
        return

    # Input fields
    language = st.text_input("Programming Language (e.g., Python, JavaScript, Java, C++)", value="Python")
    problem_description = st.text_area("Problem Description (e.g., create a function to reverse a string)", 
                                      value="create a function to reverse a string", 
                                      height=100)

    # Button to generate code
    if st.button("Generate Code"):
        if not language.strip() or not problem_description.strip():
            st.error("Please provide both a programming language and a problem description.")
            return

        with st.spinner("Generating code, plan, debugging report, and review..."):
            # Run the coding crew
            try:
                result = run_coding_crew(language, problem_description, llm)
            except Exception as e:
                st.error(f"The agents could not finish: {e}")
                return

            # Store in MongoDB
            if collection is not None:
                try:
                    task_data = {
                        "language": language,
                        "problem_description": problem_description,
                        "result": result,
                        "timestamp": datetime.now(timezone.utc)
                    }
                    collection.insert_one(task_data)
                    st.success("Task data saved to MongoDB.")
                except Exception as e:
                    st.warning(f"Failed to save to MongoDB: {e}")

            # Display results
            st.subheader("Result")
            show_result(result)

    # Display history from MongoDB
    if collection is not None:
        st.subheader("Previous Coding Tasks")
        try:
            tasks = collection.find().sort("timestamp", -1).limit(5)
            for task in tasks:
                with st.expander(f"{task['language']}: {task['problem_description']} ({task['timestamp'].strftime('%Y-%m-%d %H:%M:%S')})"):
                    show_result(task["result"])
        except Exception as e:
            st.warning(f"Failed to retrieve tasks from MongoDB: {e}")

if __name__ == "__main__":
    main()
