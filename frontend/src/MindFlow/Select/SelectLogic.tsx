import { useEffect } from "react";
import { registerControl } from "../Controls";
import DeleteSelectedButton from "./buttons/DeleteSelected";
import ClearFlowButton from "./buttons/ClearFlow";
import CenterSelectedButton from "./buttons/CenterSelected";
import { CONTROL_TYPES } from "../constants";

const SelectLogic = () => {
  useEffect(() => {
    // Register the DeleteSelected, ClearFlow and CenterSelected control
    registerControl(
      CONTROL_TYPES.NAVIGATION,
      CONTROL_TYPES.MINDMAP,
      "DELETE_SELECTED",
      DeleteSelectedButton,
      {},
      1
    );
    registerControl(
      CONTROL_TYPES.NAVIGATION,
      CONTROL_TYPES.MINDMAP,
      "CLEAR_FLOW",
      ClearFlowButton,
      {},
      1
    );
    registerControl(
      CONTROL_TYPES.NAVIGATION,
      CONTROL_TYPES.MINDMAP,
      "CENTER_SELECTED",
      CenterSelectedButton,
      {},
      1
    );
  }, []); // Empty dependency array to run only once on mount

  return null; 
  //return <SelectionDisplay />;
};

export default SelectLogic;
