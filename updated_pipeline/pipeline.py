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
from tools.clone_repo import clone_repo
from tools.list_files import list_files
from tools.edit_file import edit_file
from tools.read_file import read_file
from tools.report_write import report_write
from tools.run_shell import run_shell
from tools.sandbox_manager import create_branch, discard_attempt, commit_changes
from tools.search_code import search_code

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
    dockerfile_path: Optional[str] #dockerfile path that is present in the target_repo
    image_tag: Optional[str] #docker container image tag
    container_workdir_path: Optional[str] #path of the container that is created
    a2_max_tries = 3 #number of hypothesis agent2 gets to try
    a2_fallback_used = False #agent2 to agent1 loop
    a3_rectification_used = False #agent3 to agent1 or agent2 loop
    solution_repo_path: Optional[str]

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











