class Agent:
    def __init__(self, role='', tools=()):
        self.role, self.tools = role, list(tools)


class Crew:
    def __init__(self, agents=(), tasks=()):
        self.agents, self.tasks = list(agents), list(tasks)

    def kickoff(self, inputs=None):
        return inputs


crew = Crew(agents=[Agent('Researcher')])
