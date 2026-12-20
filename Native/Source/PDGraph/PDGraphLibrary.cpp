#include "PDGraphLibrary.h"
#include "EdGraphUtilities.h"
#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNode.h"
#include "EdGraphSchema_K2.h"
#include "Engine/Blueprint.h"
#include "Engine/SimpleConstructionScript.h"
#include "Engine/SCS_Node.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "Modules/ModuleManager.h"
#include "UObject/PackageFileSummary.h"
#include "HAL/FileManager.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, PDGraph)

int32 UPDGraphLibrary::SavedMinor(const FString& Filename)
{
    TUniquePtr<FArchive> Reader(IFileManager::Get().CreateFileReader(*Filename));
    if (!Reader) return -1;
    FPackageFileSummary Summary;
    *Reader << Summary;
    const FEngineVersion& V = Summary.SavedByEngineVersion;
    return !Reader->IsError() && V.GetMajor()==5 && V.GetChangelist()!=0 ? V.GetMinor() : -1;
}

static UEdGraph* GetTransferGraph(UBlueprint* BP, bool Construction)
{
    if (!BP) return nullptr;
    if (!Construction) return FBlueprintEditorUtils::FindEventGraph(BP);
    for (UEdGraph* G : BP->FunctionGraphs)
        if (G && G->GetName() == TEXT("UserConstructionScript")) return G;
    return nullptr;
}

FString UPDGraphLibrary::ReadGraph(UBlueprint* Blueprint, bool Construction)
{
    FString Text;
    if (UEdGraph* G = GetTransferGraph(Blueprint, Construction))
    {
        TSet<UObject*> Nodes;
        for (UEdGraphNode* Node : G->Nodes) if (Node) Nodes.Add(Node);
        if (Nodes.Num()) FEdGraphUtilities::ExportNodesToText(Nodes, Text);
    }
    return Text;
}

int32 UPDGraphLibrary::WriteGraph(UBlueprint* Blueprint, bool Construction, const FString& Data)
{
    UEdGraph* G = GetTransferGraph(Blueprint, Construction);
    if (!G || Data.IsEmpty()) return -1;
    const auto OldNodes = G->Nodes;
    for (UEdGraphNode* Old : OldNodes) if (Old) Old->DestroyNode();
    TSet<UEdGraphNode*> Imported;
    FEdGraphUtilities::ImportNodesFromText(G, Data, Imported);
    FBlueprintEditorUtils::MarkBlueprintAsModified(Blueprint);
    return Imported.Num();
}

bool UPDGraphLibrary::CompileChecked(UBlueprint* Blueprint)
{
    if (!Blueprint) return false;
    FKismetEditorUtilities::CompileBlueprint(Blueprint);
    return Blueprint->GeneratedClass && Blueprint->Status == BS_UpToDate;
}

TArray<FString> UPDGraphLibrary::DescribeActor(UBlueprint* Blueprint)
{
    TArray<FString> Out;
    if (!Blueprint || Blueprint->ParentClass != AActor::StaticClass() || !Blueprint->GeneratedClass)
        return Out;
    Out.Add(TEXT("Actor"));
    // Each field uses six strings. Keep names and GUIDs so member pins resolve.
    for (const FBPVariableDescription& V : Blueprint->NewVariables)
    {
        const FString Category = V.VarType.PinCategory.ToString();
        const bool Supported = !V.VarType.IsContainer() && !V.VarType.PinSubCategoryObject.IsValid() &&
            (Category == TEXT("bool") || Category == TEXT("int") || Category == TEXT("int64") ||
             Category == TEXT("real") || Category == TEXT("string") || Category == TEXT("name"));
        FString Value = V.DefaultValue;
        if (Supported)
        {
            if (FProperty* P = Blueprint->GeneratedClass->FindPropertyByName(V.VarName))
            {
                UObject* Defaults = Blueprint->GeneratedClass->GetDefaultObject();
                Value.Reset();
                P->ExportTextItem_Direct(Value, P->ContainerPtrToValuePtr<void>(Defaults), nullptr, Defaults, PPF_None);
            }
        }
        Out.Append({Supported ? TEXT("var") : TEXT("skip"), V.VarName.ToString(), Category,
                    V.VarType.PinSubCategory.ToString(), Value, V.VarGuid.ToString()});
    }
    if (USimpleConstructionScript* S = Blueprint->SimpleConstructionScript)
    {
        for (USCS_Node* Node : S->GetAllNodes())
        {
            if (!Node || Node == S->GetDefaultSceneRootNode()) continue;
            USceneComponent* Scene = Cast<USceneComponent>(Node->ComponentTemplate);
            UStaticMeshComponent* Mesh = Cast<UStaticMeshComponent>(Scene);
            FString Parent;
            for (USCS_Node* Other : S->GetAllNodes())
                if (Other && Other->GetChildNodes().Contains(Node)) Parent = Other->GetVariableName().ToString();
            const bool Supported = Node->ComponentClass == USceneComponent::StaticClass() ||
                                   Node->ComponentClass == UStaticMeshComponent::StaticClass();
            Out.Append({Supported && Scene ? TEXT("component") : TEXT("skip"), Node->GetVariableName().ToString(),
                        GetNameSafe(Node->ComponentClass), Parent, Scene ? Scene->GetRelativeTransform().ToString() : FString(),
                        Mesh && Mesh->GetStaticMesh() ? Mesh->GetStaticMesh()->GetPathName() : FString()});
        }
    }
    return Out;
}

TArray<FString> UPDGraphLibrary::ReadFunctions(UBlueprint* Blueprint)
{
    TArray<FString> Result;
    if (!Blueprint) return Result;
    auto AppendGraph = [&Result](UEdGraph* G, const FString& Prefix)
    {
        if (!G || G->GetName() == TEXT("UserConstructionScript")) return;
        FString Text;
        TSet<UObject*> Nodes;
        for (UEdGraphNode* Node : G->Nodes) if (Node) Nodes.Add(Node);
        if (Nodes.Num()) FEdGraphUtilities::ExportNodesToText(Nodes, Text);
        Result.Append({Prefix + G->GetName(), G->GraphGuid.ToString(), Text});
    };
    for (UEdGraph* G : Blueprint->MacroGraphs) AppendGraph(G, TEXT("Macro:"));
    for (UEdGraph* G : Blueprint->FunctionGraphs) AppendGraph(G, TEXT(""));
    for (UEdGraph* G : Blueprint->UbergraphPages)
        if (G != GetTransferGraph(Blueprint, false)) AppendGraph(G, TEXT("Event:"));
    return Result;
}

bool UPDGraphLibrary::WriteFunctions(UBlueprint* Blueprint, const TArray<FString>& Functions)
{
    if (!Blueprint || Functions.Num()%3 != 0) return false;
    for (int32 I=0; I<Functions.Num(); I+=3)
    {
        FString Label = Functions[I];
        const bool Macro = Label.RemoveFromStart(TEXT("Macro:"));
        const bool Event = !Macro && Label.RemoveFromStart(TEXT("Event:"));
        FName Name(*Label);
        if (Name.IsNone() || FindObject<UObject>(Blueprint, *Label)) return false;
        UEdGraph* G = FBlueprintEditorUtils::CreateNewGraph(Blueprint, Name,
            UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
        if (!G || !FGuid::Parse(Functions[I+1], G->GraphGuid)) return false;
        if (Macro) Blueprint->MacroGraphs.Add(G);
        else if (Event) Blueprint->UbergraphPages.Add(G);
        else Blueprint->FunctionGraphs.Add(G);
        TSet<UEdGraphNode*> Imported;
        FEdGraphUtilities::ImportNodesFromText(G, Functions[I+2], Imported);
        if (!Imported.Num() && !(Event && Functions[I+2].IsEmpty())) return false;
    }
    return true;
}

bool UPDGraphLibrary::RestoreActor(UBlueprint* Blueprint, const TArray<FString>& Fields)
{
    if (!Blueprint || Fields.Num() % 6 != 1 || Fields[0] != TEXT("Actor")) return false;
    USimpleConstructionScript* S = Blueprint->SimpleConstructionScript;
    if (!S) return false;
    TMap<FString, USCS_Node*> Nodes;
    for (int32 I=1; I<Fields.Num(); I+=6)
    {
        const FName Name(*Fields[I+1]);
        if (Fields[I] == TEXT("var"))
        {
            FEdGraphPinType Type;
            Type.PinCategory = FName(*Fields[I+2]);
            Type.PinSubCategory = FName(*Fields[I+3]);
            if (!FBlueprintEditorUtils::AddMemberVariable(Blueprint, Name, Type, Fields[I+4])) return false;
            FGuid::Parse(Fields[I+5], Blueprint->NewVariables.Last().VarGuid);
        }
        if (Fields[I] == TEXT("component"))
        {
            const bool IsMesh = Fields[I+2] == TEXT("StaticMeshComponent");
            USCS_Node* Node = S->CreateNode(IsMesh ? UStaticMeshComponent::StaticClass() : USceneComponent::StaticClass(), Name);
            USceneComponent* Component = Cast<USceneComponent>(Node->ComponentTemplate);
            FTransform Relative;
            if (!Component || !Relative.InitFromString(Fields[I+4])) return false;
            Component->SetRelativeTransform(Relative);
            if (IsMesh && !Fields[I+5].IsEmpty())
            {
                UStaticMesh* Asset = LoadObject<UStaticMesh>(nullptr,*Fields[I+5]);
                if (!Asset) return false;
                CastChecked<UStaticMeshComponent>(Component)->SetStaticMesh(Asset);
            }
            Nodes.Add(Fields[I+1], Node);
        }
    }
    for (int32 I=1; I<Fields.Num(); I+=6)
    {
        if (Fields[I] != TEXT("component")) continue;
        USCS_Node* Parent = Nodes.FindRef(Fields[I+3]);
        if (!Parent && Fields[I+3] == TEXT("DefaultSceneRoot")) Parent = S->GetDefaultSceneRootNode();
        if (Parent) Parent->AddChildNode(Nodes[Fields[I+1]]);
        else S->AddNode(Nodes[Fields[I+1]]);
    }
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(Blueprint);
    return true;
}
