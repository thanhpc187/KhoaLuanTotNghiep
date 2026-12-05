class Agent:
    def __init__(self, role='', tools=()):
        self.role, self.tools = role, list(tools)
class Crew:
    def __init__(self, agents=()):
        self.agents = list(agents)
def build_crew(topic):
    return Crew(agents=[Agent(topic)])
