/** @format */
import { useNodeContext } from "../../Node/context/useNodeContext";
import { useEdgeContext } from "../../Edge/store/useEdgeContext";
import ControlButton from "../../Controls/Components/ControlButton";
import { Eraser } from "lucide-react";
import { useState } from "react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";

/**
 * @description Button to clear all nodes and edges from the current flow.
 * Shows a confirmation dialog before proceeding.
 */
const ClearFlowButton = () => {
  const { setNodes, nodes } = useNodeContext();
  const { setEdges, visibleEdges } = useEdgeContext();
  const [showConfirm, setShowConfirm] = useState(false);

  const handleClear = () => {
    setNodes([]);
    setEdges([]);
    setShowConfirm(false);
  };

  const hasElements = nodes.length > 0 || visibleEdges.length > 0;

  return (
    <>
      <ControlButton
        key="clearFlow"
        tooltip={"Clear Entire Flow"}
        icon={<Eraser className="size-4 text-orange-500" />}
        onClick={() => setShowConfirm(true)}
        disabled={!hasElements}
      />

      <Dialog open={showConfirm} onOpenChange={setShowConfirm}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Clear Flow Canvas?</DialogTitle>
            <DialogDescription className="text-sm text-muted-foreground">
              This will remove all nodes and edges from the current flow. This action cannot be undone.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter className="flex-row gap-2 justify-end">
            <Button
              variant="outline"
              onClick={() => setShowConfirm(false)}
            >
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={handleClear}
              className="bg-orange-600 hover:bg-orange-700 text-white border-none"
            >
              <Eraser className="h-4 w-4 mr-2" />
              Clear All
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
};

export default ClearFlowButton;
