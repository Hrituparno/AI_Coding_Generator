import os
import warnings
import streamlit as st
from crewai import Agent, Task, Crew, Process, LLM
from crewai_tools import SerperDevTool, ScrapeWebsiteTool
from dotenv import load_dotenv
from pymongo import MongoClient
from datetime import datetime

load_dotenv()

# Gemini models are retired over time, so the model can be changed without editing code
MODEL = os.getenv("GEMINI_MODEL", "gemini/gemini-3.8-flash")

# Suppress warnings
warnings.filterwarnings("ignore")

# Load environment variables from .env file
def load_env_variables():
    load_dotenv()
    google_api_key = os.getenv("GOOGLE_API_KEY")
    serper_api_key = os.getenv("SERPER_API_KEY")
    mongodb_uri = os.getenv("MONGODB_URI")

    if not google_api_key:
        raise ValueError("GOOGLE_API_KEY not found in .env file.")
    if not serper_api_key:
        st.warning("SERPER_API_KEY not found in .env file. Search functionality might be limited.")
    if not mongodb_uri:
        st.warning("MONGODB_URI not found in .env file. Database functionality might be limited.")

    return google_api_key, serper_api_key, mongodb_uri

# Initialize MongoDB client
def initialize_mongodb(mongodb_uri):
    try:
        client = MongoClient(mongodb_uri)
        db = client["ai_coding_db"]
        collection = db["coding_tasks"]
        st.success("Connected to MongoDB successfully.")
        return collection
    except Exception as e:
        st.error(f"Error connecting to MongoDB: {e}")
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
        st.success(f"CrewAI LLM initialized successfully with {MODEL}.")
        return llm
    except Exception as e:
        st.error(f"Error initializing CrewAI LLM: {e}")
        return None

# Initialize tools
def initialize_tools(serper_api_key):
    search_tool = SerperDevTool(api_key=serper_api_key) if serper_api_key else None
    scraper_tool = ScrapeWebsiteTool()
    return search_tool, scraper_tool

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
        verbose=True,
        llm=llm
    )

    result = coding_crew.kickoff()
    return result

# Streamlit app
def main():
    st.set_page_config(page_title="AI Coding Agent", page_icon="💻")
    st.title("AI Coding Agent")
    st.write("Enter a programming language and problem description to generate, debug, and review code.")

    # Load environment variables
    google_api_key, serper_api_key, mongodb_uri = load_env_variables()

    # Initialize MongoDB
    collection = initialize_mongodb(mongodb_uri) if mongodb_uri else None

    # Initialize LLM
    llm = initialize_llm(google_api_key)
    if not llm:
        st.error("Exiting due to LLM initialization failure.")
        return

    # Initialize tools
    search_tool, scraper_tool = initialize_tools(serper_api_key)

    # Input fields
    language = st.text_input("Programming Language (e.g., Python, JavaScript, Java, C++)", value="Python")
    problem_description = st.text_area("Problem Description (e.g., create a function to reverse a string)", 
                                      value="create a function to reverse a string", 
                                      height=100)

    # Button to generate code
    if st.button("Generate Code"):
        if not language or not problem_description:
            st.error("Please provide both a programming language and a problem description.")
            return

        with st.spinner("Generating code, plan, debugging report, and review..."):
            # Run the coding crew
            final_report = run_coding_crew(language, problem_description, llm)

            # Store in MongoDB
            if collection is not None:
                try:
                    task_data = {
                        "language": language,
                        "problem_description": problem_description,
                        "result": str(final_report),
                        "timestamp": datetime.utcnow()
                    }
                    collection.insert_one(task_data)
                    st.success("Task data saved to MongoDB.")
                except Exception as e:
                    st.warning(f"Failed to save to MongoDB: {e}")

            # Display results
            st.subheader("Final Coding Report")
            st.write(final_report)

    # Display history from MongoDB
    if collection is not None:
        st.subheader("Previous Coding Tasks")
        try:
            tasks = collection.find().sort("timestamp", -1).limit(5)
            for task in tasks:
                with st.expander(f"{task['language']}: {task['problem_description']} ({task['timestamp'].strftime('%Y-%m-%d %H:%M:%S')})"):
                    st.write(task["result"])
        except Exception as e:
            st.warning(f"Failed to retrieve tasks from MongoDB: {e}")

if __name__ == "__main__":
    main()
