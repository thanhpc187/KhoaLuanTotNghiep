class Agent:
    def __init__(self, name='', tools=(), handoffs=()):
        self.name, self.tools, self.handoffs = name, list(tools), list(handoffs)
def build_agent():
    return Agent('triage')
