"""
the general rule to deciding if you should create a new state variable for this particular task or not:
1. the info needs to be passed from one node to another
2. router function needs to choose the next node
"""

"""
one important thing about the docker container:
pull up the dockerfile in the repo or look for requirements.txt, if repo doesn't have it then just end it.
based on the dockerfile or the requirements.txt create an image and intialize the docker container.
after the intialization, there might be problems like name conflicts, for this try random name for the container and store it in the state variable, 
incase name conflict occurs, just try again, do it for 3 times max, chances of this is almost zero mathematically.
container needs to be distroyed after work completion of each agent, just incase keep this check in the state variables and at the end of the pipeline verify for this thing and delete it if there are containers,
there might be a chance that the user stops the execution in between, if he does make sure to delete the containers that were created in this pipeline.
I am keeping this simple because i want to work on something that is used in production repositories.
I think its best to delete the container when agent3 is like ok everything is fine.

if other things:
to loop back to agent1 from agent1, agent2 should invoke a tool that updates the state variable,
when this tool is invoked clear out the agent1 state varibles. Clear out the agent2 state variables when agent2 is invoked after agent1 retry,
we would also have to reset the counter everytime it loops back to its previous agent for help

"""
#remember one thing, conditional edges can't update the state variables

#library imports
from typing import TypedDict, Optional
from internal_graphs.Agent1 import Agent1
from internal_graphs.Agent2 import Agent2
from internal_graphs.Agent3 import Agent3
from tools.clone_repo import clone_repo
from tools.list_files import list_files
from tools.edit_file import edit_file
from tools.read_file import read_file
from tools.report_write import report_write
from tools.run_shell import run_shell
from tools.sandbox_manager import create_branch, discard_attempt, commit_changes
from tools.search_code import search_code
from tools.containerize import containerize #this tool will take the docker image and create a container
from updated_pipeline.helper_functions.agent_initialization import AGENT_REGISTRY, initialize_and_verify_agents
from pathlib import Path

class PipelineState(TypedDict):
    user_prompt: str 
    git_url: str 
    job_id: str
    failed_stage: Optional[str] #to hold which stage failed 
    failed_reason: Optional[str] #to hold why it failed 
    file_mainfest: Optional[list[str]] #path of files in target_repo and number code lines in each
    clonned_repo_path: Optional[str] 
    api_init_status: Optional[bool] 
    container_id: Optional[int]
    dockerfile_path: Optional[str] #this is stored as target_repo/dockerfile
    image_tag: Optional[str] #docker container image tag
    container_workdir_path: Optional[str] #path of the container that is created
    a1_llm: str #llm for agent1
    a2_llm: str #llm for agent2
    a3_llm: str #llm for agent3
    a2_max_tries = 3 #number of hypothesis agent2 gets to try
    a2_trial_history: Optional[str]
    a2_fallback_used = False #agent2 to agent1 loop
    a3_rectification_used = False #agent3 to agent1 or agent2 loop
    solution_repo_path: Optional[str]

#i will ask for user prompt and git url in the main function
#i will call the initialize and verify agent function in the main function and pass the name as i call the outer pipeline
#all the node functions:

def clone_repo_node(state: PipelineState):
    
    print(f"clonning: {state["git_url"]}")    
    repo_url = state["git_url"]
    result = clone_repo(repo_url)

    if result["success"]:
        print(f"clonned at: {state["clonned_repo_path"]}")
        return {"clonned_repo_path": result["relative_path"]}
    else:
        return {"failed_stage": "clone_repo_node", "failed_reason": result["error"]}

def scan_repo_files(state: PipelineState):

    print(f"scanning: {state.get("clonned_repo_path")}")
    result = list_files()

    if result["success"]:
        print("done scanning")
        return {"file_manifest": result["file_manifest"]}
    else:
        return {"failed_stage": "scan_repo_files", "failed_reason": result["error"]}

"""
different agents will experiment around in the container, it means there will be lot of 
temp files in the container, so everytime we want to switch from agent1 to agent2 or to 3 we want to delete those temp files
so a function to delete those things and use it after every agent execution
"""

def initialize_agents(state: PipelineState):

    print("initializing all three agents...")
    try:
        agent1_tools = {
            "read_file": read_file,
            "get_repo_symbols": get_repo_symbols,
            "extract_function": extract_function,
            "search_code": search_code,
            "run_shell": run_shell, #need to modify this so that it is capable of running the files in the container
            "probe_file": probe_file, #this tool gives ability to agent1 to experiment around in the cotaniner to detect bug linkage across multiple files
            "submit_context": submit_context
        }

        agent2_tools = {
            "read_file": read_file,
            "get_repo_symbols": get_repo_symbols,
            "extract_function": extract_function,
            "search_code": search_code,
            "run_shell": run_shell,
            "write_file": write_file,
            "edit_file": edit_file,
            "revert_file": revert_file,
            "submit_context": submit_context
        }

        agent3_tools = {
            "read_file": read_file,
            "get_repo_symbols": get_repo_symbols,
            "extract_function": extract_function,
            "search_code": search_code,
            "run_shell": run_shell,
            "get_git_diff": get_git_diff,
            "a3_write_file": a3_write_file,
            "submit_context": submit_context
        }

        llm1, llm2, llm3 = AGENT_REGISTRY["agent1"], AGENT_REGISTRY["agent2"], AGENT_REGISTRY["agent3"]

        agent1 = Agent1(
            llm1,
            agent1_tools,
            llm1_prompt
        )

        agent2 = Agent2(
            llm2, 
            agent2_tools,
            llm2_prompt
        )

        agent3 = Agent3(
            llm3, 
            agent3_tools,
            llm3_prompt
        )

        print("successfully initialized the agents")
        return {}

    except Exception as e:
        print("agents couldn't be initialized")
        return {"failed_stage": "agent initialization", "failed_reason": str(e)}
        
def container_initialization(state: PipelineState):
    print("creating container...")
    
    try:
        dockerfile_path = next(
            (p for p in state["file_mainfest"] if Path(p).name.lower() == "dockerfile"),
              None)
        result = containerize(dockerfile_path)

        if result["success"]:
            print("container initialized successfully")
            return {""}






    









