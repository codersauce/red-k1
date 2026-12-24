"""Local completion server. Record executeCommand requests without running them."""

from pathlib import Path
import sys

from resolve_lsp_fixture import Server


def operation(phase):
    return dict(title="Record selection", command="fixture." + phase, arguments=[
        {"name": "α", "choice": True}, 42, ["one", "two"], None,
    ])


class Recorder(Server):
    def offer(self):
        item = super().offer()
        if self.case in ("direct", "simple", "snippet", "bad-edit", "missing-args", "malformed", "empty"):
            item.pop("data", None)
            item.pop("additionalTextEdits", None)
        item["command"] = operation("initial")
        if self.case in ("resolve-only", "hold-ready"):
            item.pop("command")
        if self.case == "missing-args":
            item["command"].pop("arguments")
        if self.case == "malformed":
            item["command"]["arguments"] = {"invalid": True}
        if self.case == "empty":
            item["command"]["command"] = ""
        if self.case == "snippet":
            item.update(insertTextFormat=2, insertText="Widget(" + "$" + "{1:item})$0")
        if self.case == "bad-edit":
            point = dict(line=50, character=0)
            item["textEdit"] = dict(range=dict(start=point, end=point), newText="wrong")
        return item

    def request(self, method, params):
        if method == "initialize":
            self.state["commands"] = []
        if method == "workspace/executeCommand":
            self.state["commands"].append([params, self.text, self.state["version"]])
            self.store()
            return None
        result = super().request(method, params)
        if method == "completionItem/resolve" and isinstance(result, dict) and result.get("label"):
            if self.case == "wrong-label":
                result["label"] = "Other"
            elif self.case == "wrong-token":
                result["data"] = {"id": 42}
            elif self.case == "wrong-text":
                result["insertText"] = "Different"
            elif self.case == "wrong-kind":
                result["kind"] = 2
            elif self.case == "wrong-range":
                result["textEdit"] = dict(range=dict(start=dict(line=1, character=8),
                                                     end=dict(line=1, character=9)), newText="Swapped")
            elif self.case == "shuffled":
                result["data"] = dict(context={"length": 7, "name": "β"}, id=self.count)
            elif self.case == "omit":
                result = {"label": "Widget"}
            result["command"] = operation("resolved")
        return result


if __name__ == "__main__":
    server = Recorder(sys.argv[1], Path(sys.argv[2]))
    try:
        server.run()
    except Exception as exc:
        server.state["error"] = str(exc)
        server.store()
        raise
