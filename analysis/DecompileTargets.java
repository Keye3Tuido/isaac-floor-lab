import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;

public class DecompileTargets extends GhidraScript {
    @Override
    public void run() throws Exception {
        DecompInterface decompiler = new DecompInterface();
        decompiler.toggleCCode(true);
        decompiler.toggleSyntaxTree(true);
        if (!decompiler.openProgram(currentProgram)) {
            printerr("Cannot open program in decompiler");
            return;
        }
        for (String arg : getScriptArgs()) {
            long value = Long.decode(arg);
            Address address = currentProgram.getAddressFactory().getDefaultAddressSpace().getAddress(value);
            Function function = getFunctionAt(address);
            if (function == null) {
                function = createFunction(address, null);
            }
            if (function == null) {
                printerr("No function at " + arg);
                continue;
            }
            println("\n/* ===== TARGET " + arg + " : " + function.getName() + " ===== */");
            DecompileResults result = decompiler.decompileFunction(function, 300, monitor);
            if (result.decompileCompleted() && result.getDecompiledFunction() != null) {
                println(result.getDecompiledFunction().getC());
            } else {
                printerr("Failed to decompile " + arg + ": " + result.getErrorMessage());
            }
        }
        decompiler.dispose();
    }
}
