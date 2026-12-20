#include "PDGraphLibrary.h"
#include "Materials/Material.h"
#if ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION == 1
#include "Engine/UserDefinedEnum.h"
#include "NiagaraParameterCollection.h"
#include "MetasoundFrontendGraph.h"
#include "MetasoundUObjectRegistry.h"
#include "MetasoundAssetBase.h"
#include "NiagaraSystem.h"
#include "NiagaraComponent.h"
#include "Components/ChildActorComponent.h"
#include "Engine/DataAsset.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "MetasoundFrontendDocument.h"
#include "Materials/MaterialParameterCollection.h"
#include "Blueprint/WidgetTree.h"
#include "Components/PanelWidget.h"
#include "Components/PanelSlot.h"
#include "Engine/TimelineTemplate.h"
#include "Factories.h"
#include "Curves/CurveFloat.h"
#include "Engine/UserDefinedStruct.h"
#include "Kismet2/StructureEditorUtils.h"
#include "UserDefinedStructure/UserDefinedStructEditorData.h"
#include "Materials/MaterialInstanceConstant.h"
#include "StaticParameterSet.h"
#endif
#include "Materials/MaterialExpression.h"
#include "Materials/MaterialFunction.h"
#include "UObject/UnrealType.h"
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
#include "Engine/StaticMeshActor.h"
#include "Sound/SoundCue.h"
#include "Sound/SoundNodeSwitch.h"
#include "Sound/SoundNodeWavePlayer.h"
#include "Sound/SoundWave.h"

static bool PDActorParent(UBlueprint* BP)
{
#if ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION == 1
    if (BP->ParentClass==AStaticMeshActor::StaticClass()) return true;
#endif
    return BP->ParentClass==AActor::StaticClass();
}
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "Modules/ModuleManager.h"
#include "UObject/PackageFileSummary.h"
#include "HAL/FileManager.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, PDGraph)

UObject* UPDGraphLibrary::CreateControl(UBlueprint* Blueprint, UObject* Parent, const FString& Kind, const FString& Label)
{
#if ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION == 1
    if (!Blueprint || Label.IsEmpty() || Kind.IsEmpty()) return nullptr;
    UWidgetTree* Tree=FindObject<UWidgetTree>(Blueprint,TEXT("WidgetTree"));
    UClass* Class=FindObject<UClass>(nullptr,*(TEXT("/Script/UMG.")+Kind));
    if (!Tree || !Class || !Class->IsChildOf(UWidget::StaticClass()) ||
        Class->HasAnyClassFlags(CLASS_Abstract) || FindObject<UObject>(Tree,*Label)) return nullptr;
    UPanelWidget* Panel=Cast<UPanelWidget>(Parent);
    if (Parent && (!Panel || Panel->GetOuter()!=Tree)) return nullptr;
    UWidget* Control=Tree->ConstructWidget<UWidget>(Class,FName(*Label));
    if (!Control) return nullptr;
    if (Panel)
    {
        if (!Panel->AddChild(Control)) return nullptr;
    }
    else Tree->RootWidget=Control;
    return Control;
#else
    return nullptr;
#endif
}

bool UPDGraphLibrary::SetAssetField(UObject* Asset, bool Slot, const FString& Field, int32 Index, const FString& Value)
{
#if ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION == 1
    if (!IsValid(Asset) || Index < -1 || Index>4096) return false;
    if (Slot)
    {
        UWidget* Control=Cast<UWidget>(Asset);
        if (!Control || !Control->Slot) return false;
        Asset=Control->Slot;
    }
    static const TSet<FString> Types={TEXT("MaterialParameterCollection"),TEXT("TextureRenderTarget2D"),
        TEXT("TextureRenderTargetVolume"),TEXT("TextureRenderTargetCube"),TEXT("RuntimeVirtualTexture"),
        TEXT("SoundClass"),TEXT("AudioBus"),TEXT("PhysicalMaterial")};
    if (Asset->IsA<UPrimaryDataAsset>() && (!Asset->GetClass()->ClassGeneratedBy || Field.IsEmpty())) return false;
    if (!Asset->IsA<UPrimaryDataAsset>() && !Types.Contains(Asset->GetClass()->GetName()) && !Asset->IsA<UWidget>() && !Asset->IsA<UPanelSlot>()) return false;
    FProperty* P=Asset->GetClass()->FindPropertyByName(FName(*Field));
    if (!P || P->HasAnyPropertyFlags(CPF_Transient|CPF_Deprecated|CPF_InstancedReference)) return false;
    if (Asset->IsA<UPrimaryDataAsset>() && P->GetOwnerClass()!=Asset->GetClass()) return false;
    void* Address=P->ContainerPtrToValuePtr<void>(Asset);
    if (Index>=0)
    {
        FArrayProperty* Array=CastField<FArrayProperty>(P);
        if (!Array || Index>65535 || (!Asset->IsA<UPrimaryDataAsset>() && Field!=TEXT("ScalarParameters") && Field!=TEXT("VectorParameters") &&
            Field!=TEXT("ChildClasses"))) return false;
        FScriptArrayHelper Helper(Array,Address);
        Helper.ExpandForIndex(Index);
        Address=Helper.GetRawPtr(Index);
        P=Array->Inner;
    }
    const TCHAR* End=P->ImportText_Direct(*Value,Address,Asset,PPF_None);
    return End && !*End;
#else
    return false;
#endif
}

// For a complete graph the editor's clipboard path would rename existing
// timelines and custom events. Keep the serialized identities instead.
static void PDImportGraph(UEdGraph* Graph, const FString& Data, TSet<UEdGraphNode*>& Imported)
{
#if ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION == 1
    if (Data.StartsWith(TEXT("PD_FULL_GRAPH\n")))
    {
        struct FGraphReader final : FCustomizableTextObjectFactory
        {
            UEdGraph* G;
            TSet<UEdGraphNode*>& Nodes;
            FGraphReader(UEdGraph* Target,TSet<UEdGraphNode*>& Out)
                : FCustomizableTextObjectFactory(GWarn),G(Target),Nodes(Out) {}
            bool CanCreateClass(UClass* C,bool& Skip) const override
            {
                Skip=true;
                return C && C->IsChildOf(UEdGraphNode::StaticClass()) &&
                    !C->HasAnyClassFlags(CLASS_Abstract) &&
                    (C->GetPathName().StartsWith(TEXT("/Script/BlueprintGraph.K2Node_")) ||
                     C->GetPathName()==TEXT("/Script/UnrealEd.EdGraphNode_Comment"));
            }
            void ProcessConstructedObject(UObject* Obj) override
            {
                if (UEdGraphNode* N=Cast<UEdGraphNode>(Obj))
                {
                    G->Nodes.Add(N);
                    Nodes.Add(N);
                }
            }
        };
        FGraphReader Reader(Graph,Imported);
        Reader.ProcessBuffer(Graph,RF_Transactional,Data.Mid(14).Replace(
            TEXT("\n   bDefaultsToPureFunc="), TEXT("\n   bIsPureFunc=")));
        return;
    }
#endif
    FEdGraphUtilities::ImportNodesFromText(Graph,Data,Imported);
}

bool UPDGraphLibrary::RestoreCurve(UObject* Curve, const TArray<FString>& Lines)
{
#if ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION == 1
    if (!IsValid(Curve) || !Curve->IsA<UCurveBase>() || Lines.IsEmpty()) return false;
    for (const FString& Line : Lines)
    {
        FString Field, Value, Base, Suffix;
        if (!Line.Split(TEXT("="), &Field, &Value)) return false;
        const int32 Index = Field.Split(TEXT("("),&Base,&Suffix) ? FCString::Atoi(*Suffix) : 0;
        if (!Base.IsEmpty()) Field = Base;
        if (Field != TEXT("FloatCurve") && Field != TEXT("FloatCurves") && Field != TEXT("bIsEventCurve") &&
            !Field.StartsWith(TEXT("Adjust")) && Field != TEXT("bClampColor")) return false;
        FProperty* P = Curve->GetClass()->FindPropertyByName(FName(*Field));
        if (!P || Index<0 || Index>=P->ArrayDim ||
            !P->ImportText_Direct(*Value,P->ContainerPtrToValuePtr<void>(Curve,Index),Curve,PPF_None)) return false;
    }
    return true;
#else
    return false;
#endif
}

bool UPDGraphLibrary::RestoreMembers(UBlueprint* Blueprint, const TArray<FString>& Variables, const TArray<FString>& Defaults)
{
#if ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION == 1
    if (!Blueprint || (!PDActorParent(Blueprint) && Blueprint->ParentClass!=UPrimaryDataAsset::StaticClass()) || !Blueprint->NewVariables.IsEmpty() ||
        Variables.Num()!=Defaults.Num()) return false;
    FArrayProperty* P = FindFProperty<FArrayProperty>(UBlueprint::StaticClass(), TEXT("NewVariables"));
    if (!P) return false;
    TArray<FBPVariableDescription> Fields;
    for (int32 I=0; I<Variables.Num(); ++I)
    {
        FBPVariableDescription& D = Fields.AddDefaulted_GetRef();
        if (!P->Inner->ImportText_Direct(*Variables[I],&D,Blueprint,PPF_None) ||
            D.VarName.IsNone() || !D.VarGuid.IsValid() ||
            (Variables[I].Contains(TEXT("PinSubCategoryObject=")) && !D.VarType.PinSubCategoryObject.IsValid())) return false;
        D.DefaultValue=Defaults[I];
    }
    Blueprint->NewVariables=MoveTemp(Fields);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(Blueprint);
    return true;
#else
    return false;
#endif
}

bool UPDGraphLibrary::RestoreTimeline(UBlueprint* Blueprint, const FString& Label, const TArray<FString>& Lines, const TArray<FString>& Curves)
{
#if ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION == 1
    if (!Blueprint || !Blueprint->GeneratedClass || (!PDActorParent(Blueprint)) ||
        Label.IsEmpty() || Curves.IsEmpty() || Curves.Num()%2) return false;
    UTimelineTemplate* Timeline = FBlueprintEditorUtils::AddNewTimeline(Blueprint,FName(*Label));
    if (!Timeline) return false;
    for (const FString& Line : Lines)
    {
        FString Field,Value;
        if (!Line.Split(TEXT("="),&Field,&Value)) return false;
        if (Field!=TEXT("TimelineGuid") && Field!=TEXT("LengthMode") && Field!=TEXT("TimelineLength") &&
            Field!=TEXT("bAutoPlay") && Field!=TEXT("bLoop") && Field!=TEXT("bIgnoreTimeDilation")) return false;
        FProperty* P=Timeline->GetClass()->FindPropertyByName(FName(*Field));
        if (!P || !P->ImportText_InContainer(*Value,Timeline,Timeline,PPF_None)) return false;
    }
    for (int32 I=0; I<Curves.Num(); I+=2)
    {
        const bool External=Curves[I+1].StartsWith(TEXT("/Game/"));
        UCurveFloat* Curve=External ? LoadObject<UCurveFloat>(nullptr,*Curves[I+1]) :
            // Placed timeline components reference this curve from the level package.
            NewObject<UCurveFloat>(Blueprint->GeneratedClass,NAME_None,RF_Transactional | RF_Public);
        if (!Curve || (!External && !RestoreCurve(Curve,{Curves[I+1]}))) return false;
        FTTFloatTrack& T=Timeline->FloatTracks.AddDefaulted_GetRef();
        T.CurveFloat=Curve;
        T.bIsExternalCurve=External;
        T.SetTrackName(FName(*Curves[I]),Timeline);
    }
    return true;
#else
    return false;
#endif
}

bool UPDGraphLibrary::RestoreType(UObject* Asset, const FString& Identity, const TArray<FString>& Entries, int32 NextId)
{
#if ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION == 1
    if (!IsValid(Asset) || Entries.IsEmpty() || NextId < 0) return false;
    if (UUserDefinedEnum* Enum = Cast<UUserDefinedEnum>(Asset))
    {
        if (Entries.Num() > 255) return false;
        TArray<TPair<FName,int64>> Names;
        TSet<FName> Seen;
        for (const FString& Key : Entries)
        {
            if (!Key.StartsWith(TEXT("NewEnumerator")) || Seen.Contains(FName(*Key))) return false;
            Seen.Add(FName(*Key));
            Names.Emplace(FName(*(Enum->GetName()+TEXT("::")+Key)), Names.Num());
        }
        if (!Enum->SetEnums(Names,UEnum::ECppForm::Namespaced)) return false;
        FProperty* Map = Enum->GetClass()->FindPropertyByName(TEXT("DisplayNameMap"));
        FProperty* Id = Enum->GetClass()->FindPropertyByName(TEXT("UniqueNameIndex"));
        if (!Map || !Id || !Map->ImportText_InContainer(*Identity,Enum,Enum,PPF_None)) return false;
        Id->ImportText_InContainer(*FString::FromInt(NextId),Enum,Enum,PPF_None);
        Enum->MarkPackageDirty();
        return Enum->NumEnums()==Entries.Num()+1;
    }
    if (UUserDefinedStruct* Struct = Cast<UUserDefinedStruct>(Asset))
    {
        FGuid Guid;
        if (!FGuid::Parse(Identity,Guid) || !Struct->EditorData) return false;
        FArrayProperty* P = FindFProperty<FArrayProperty>(Struct->EditorData->GetClass(),TEXT("VariablesDescriptions"));
        if (!P) return false;
        TArray<FStructVariableDescription> Fields;
        TSet<FName> Seen;
        for (const FString& Entry : Entries)
        {
            FStructVariableDescription& D = Fields.AddDefaulted_GetRef();
            if (!P->Inner->ImportText_Direct(*Entry,&D,Struct->EditorData,PPF_None) ||
                !D.VarGuid.IsValid() || D.VarName.IsNone() || Seen.Contains(D.VarName) ||
                !FStructureEditorUtils::CanHaveAMemberVariableOfType(Struct,D.ToPinType())) return false;
            Seen.Add(D.VarName);
        }
        Struct->Guid=Guid;
        FStructureEditorUtils::GetVarDesc(Struct)=MoveTemp(Fields);
        if (FProperty* Id=Struct->EditorData->GetClass()->FindPropertyByName(TEXT("UniqueNameId")))
            Id->ImportText_InContainer(*FString::FromInt(NextId),Struct->EditorData,Struct,PPF_None);
        Struct->Status=UDSS_Dirty;
        FStructureEditorUtils::CompileStructure(Struct);
        Struct->MarkPackageDirty();
        return Struct->Status==UDSS_UpToDate;
    }
#endif
    return false;
}

bool UPDGraphLibrary::SetShaderField(UObject* Target, bool EditorData, const FString& Field, int32 Index, const FString& Value)
{
#if ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION == 1
    if (!IsValid(Target) || Index < -1 || Index > 4096) return false;
    if (UMaterialInstanceConstant* Instance = Cast<UMaterialInstanceConstant>(Target))
    {
        if (Field != TEXT("StaticParametersRuntime") || Index != -1) return false;
        FStaticParameterSet Parameters;
        if (!Value.StartsWith(TEXT("(StaticSwitchParameters=")) || Value.Contains(TEXT("MaterialLayers"))) return false;
        UScriptStruct* Type = FStaticParameterSetEditorOnlyData::StaticStruct();
        if (!Type->ImportText(*Value, &Parameters.EditorOnly, Target, PPF_None, GLog, FString(TEXT("StaticParameters"))) ||
            !Parameters.EditorOnly.StaticSwitchParameters.Num()) return false;
        // Layer stacks are not restored. UE indexes them during the permutation update.
        for (const FStaticSwitchParameter& Switch : Parameters.EditorOnly.StaticSwitchParameters)
            if (Switch.ParameterInfo.Association != EMaterialParameterAssociation::GlobalParameter ||
                Switch.ParameterInfo.Index != INDEX_NONE) return false;
        Instance->UpdateStaticPermutation(Parameters);
        return true;
    }
    if (UMaterial* M = Cast<UMaterial>(Target))
    {
        if (EditorData) Target = M->GetEditorOnlyData();
    }
    else if (!Target->IsA<UMaterialExpression>() && !Target->IsA<UMaterialFunction>()) return false;
    if (!Target || Field == TEXT("ExpressionCollection") || Field == TEXT("EditorOnlyData") ||
        Field == TEXT("Material") || Field == TEXT("Function") || Field == TEXT("GraphNode")) return false;
    FProperty* P = Target->GetClass()->FindPropertyByName(FName(*Field));
    if (!P || P->HasAnyPropertyFlags(CPF_Transient | CPF_Deprecated)) return false;
    void* Address = P->ContainerPtrToValuePtr<void>(Target);
    if (Index >= 0 && P->ArrayDim > 1)
    {
        if (Index >= P->ArrayDim) return false;
        Address = P->ContainerPtrToValuePtr<void>(Target, Index);
    }
    else if (Index >= 0)
    {
        FArrayProperty* Array = CastField<FArrayProperty>(P);
        if (!Array) return false;
        FScriptArrayHelper Helper(Array, Address);
        Helper.ExpandForIndex(Index);
        Address = Helper.GetRawPtr(Index);
        P = Array->Inner;
    }
    const TCHAR* End = P->ImportText_Direct(*Value, Address, Target, PPF_None);
    return End && !*End;
#else
    return false;
#endif
}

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
    PDImportGraph(G, Data, Imported);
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
    if (!Blueprint || !PDActorParent(Blueprint) || !Blueprint->GeneratedClass)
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
            FString AssetPath=Mesh && Mesh->GetStaticMesh() ? Mesh->GetStaticMesh()->GetPathName() : FString();
            bool IsEffect=false;
#if ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION == 1
            if (Scene && Scene->GetClass()->GetPathName()==TEXT("/Script/Text3D.Text3DComponent"))
            {
                if (auto* Text=FindFProperty<FTextProperty>(Scene->GetClass(),TEXT("Text")))
                {
                    IsEffect=true;
                    AssetPath=Text->GetPropertyValue_InContainer(Scene).ToString();
                }
            }
            if (auto* Child=Cast<UChildActorComponent>(Scene))
            {
                IsEffect=true;
                if (Child->GetChildActorClass()) AssetPath=Child->GetChildActorClass()->GetPathName();
            }
            if (auto* FX=Cast<UNiagaraComponent>(Scene))
            {
                IsEffect=true;
                if (FX->GetAsset()) AssetPath=FX->GetAsset()->GetPathName()+(FX->bAutoActivate ? TEXT("|1") : TEXT("|0"));
            }
#endif
            const bool Supported = IsEffect || Node->ComponentClass == USceneComponent::StaticClass() ||
                                   Node->ComponentClass == UStaticMeshComponent::StaticClass();
            Out.Append({Supported && Scene ? TEXT("component") : TEXT("skip"), Node->GetVariableName().ToString(),
                        GetNameSafe(Node->ComponentClass), Parent, Scene ? Scene->GetRelativeTransform().ToString() : FString(),
                        AssetPath});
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
        PDImportGraph(G, Functions[I+2], Imported);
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
            UClass* ComponentType=IsMesh ? UStaticMeshComponent::StaticClass() : USceneComponent::StaticClass();
#if ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION == 1
            if (Fields[I+2]==TEXT("Text3DComponent"))
            {
                ComponentType=FindObject<UClass>(nullptr,TEXT("/Script/Text3D.Text3DComponent"));
                if (!ComponentType || !ComponentType->IsChildOf(USceneComponent::StaticClass())) return false;
            }
            if (Fields[I+2]==TEXT("ChildActorComponent")) ComponentType=UChildActorComponent::StaticClass();
            if (Fields[I+2]==TEXT("NiagaraComponent")) ComponentType=UNiagaraComponent::StaticClass();
#endif
            USCS_Node* Node = S->CreateNode(ComponentType, Name);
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
#if ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION == 1
            if (Fields[I+2]==TEXT("Text3DComponent"))
            {
                auto* Text=FindFProperty<FTextProperty>(ComponentType,TEXT("Text"));
                if (!Text) return false;
                Text->SetPropertyValue_InContainer(Component,FText::FromString(Fields[I+5]));
            }
            if (auto* Child=Cast<UChildActorComponent>(Component))
            {
                if (!Fields[I+5].StartsWith(TEXT("/Game/"))) return false;
                UClass* Class=LoadClass<AActor>(nullptr,*Fields[I+5]);
                if (!Class || Class==Blueprint->GeneratedClass) return false;
                Child->SetChildActorClass(Class);
            }
            if (auto* FX=Cast<UNiagaraComponent>(Component))
            {
                FString Path,Active;
                if (!Fields[I+5].Split(TEXT("|"),&Path,&Active) || !Path.StartsWith(TEXT("/Game/"))) return false;
                UNiagaraSystem* System=LoadObject<UNiagaraSystem>(nullptr,*Path);
                if (!System) return false;
                FX->SetAsset(System);
                FX->SetAutoActivate(Active==TEXT("1"));
            }
#endif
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

bool UPDGraphLibrary::WaveSelector(UObject* Asset, const TArray<FString>& Paths, bool Verify)
{
#if ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION == 1
    USoundCue* Cue=Cast<USoundCue>(Asset);
    if (!Cue || Paths.IsEmpty() || Paths.Num()>32) return false;
    TArray<USoundWave*> Waves;
    for (const FString& Path : Paths)
    {
        if (!Path.StartsWith(TEXT("/Game/"))) return false;
        USoundWave* Wave=LoadObject<USoundWave>(nullptr,*Path);
        if (!Wave || Wave->Duration<=0) return false;
        Waves.Add(Wave);
    }
    const FName Param(TEXT("SampleIndex"));
    if (!Verify)
    {
        if (Cue->FirstNode) return false;
        USoundNodeSwitch* Switch=Cue->ConstructSoundNode<USoundNodeSwitch>(USoundNodeSwitch::StaticClass(),false);
        if (Waves.Num()>Switch->GetMaxChildNodes()) return false;
        Switch->IntParameterName=Param;
        Switch->GraphNode->NodePosX=-350;
        int32 Index=0;
        for (USoundWave* Wave : Waves)
        {
            USoundNodeWavePlayer* Player=Cue->ConstructSoundNode<USoundNodeWavePlayer>(USoundNodeWavePlayer::StaticClass(),false);
            Player->SetSoundWave(Wave);
            Player->GraphNode->NodePosX=-750;
            Player->GraphNode->NodePosY=Index*170;
            if (Index==Switch->ChildNodes.Num()) Switch->InsertChildNode(Index);
            Switch->ChildNodes[Index++]=Player;
        }
        if (Switch->ChildNodes.Num()!=Waves.Num()) return false;
        Cue->FirstNode=Switch;
        Cue->LinkGraphNodesFromSoundNodes();
        Cue->PostEditChange();
    }
    USoundNodeSwitch* Root=Cast<USoundNodeSwitch>(Cue->FirstNode);
    if (!Root || Root->IntParameterName!=Param || Root->ChildNodes.Num()!=Waves.Num()) return false;
    for (int32 I=0; I<Waves.Num(); ++I)
    {
        USoundNodeWavePlayer* Player=Cast<USoundNodeWavePlayer>(Root->ChildNodes[I]);
        if (!Player || Player->GetSoundWave()!=Waves[I]) return false;
    }
    return true;
#else
    return false;
#endif
}

bool UPDGraphLibrary::FillCollection(UObject* Asset, UObject* Source, const FString& Prefix, const TArray<FString>& Entries)
{
#if ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION == 1
    auto* NPC=Cast<UNiagaraParameterCollection>(Asset);
    auto* MPC=Cast<UMaterialParameterCollection>(Source);
    if (!NPC || !MPC || Prefix.IsEmpty() || Entries.IsEmpty() || Entries.Num()%3 || NPC->GetParameters().Num()) return false;
    auto* NS=FindFProperty<FNameProperty>(NPC->GetClass(),TEXT("Namespace"));
    auto* Link=FindFProperty<FObjectPropertyBase>(NPC->GetClass(),TEXT("SourceMaterialCollection"));
    if (!NS || !Link) return false;
    NPC->Modify();
    NS->SetPropertyValue_InContainer(NPC,FName(*Prefix));
    Link->SetObjectPropertyValue_InContainer(NPC,MPC);
    for (int32 I=0; I<Entries.Num(); I+=3)
    {
        const FName Key(*Entries[I]);
        const FString& Type=Entries[I+1];
        const FString& Value=Entries[I+2];
        if (Type==TEXT("float"))
        {
            float Scalar;
            if (!LexTryParseString(Scalar,*Value) || !FMath::IsFinite(Scalar)) return false;
            FNiagaraVariable V(FNiagaraTypeDefinition::GetFloatDef(),Key);
            V.SetValue(Scalar);
            NPC->AddParameter(V);
        }
        else if (Type==TEXT("color"))
        {
            FLinearColor Color;
            if (!Color.InitFromString(Value)) return false;
            FNiagaraVariable V(FNiagaraTypeDefinition::GetColorDef(),Key);
            V.SetValue(Color);
            NPC->AddParameter(V);
        }
        else return false;
    }
    return NPC->GetParameters().Num()==Entries.Num()/3;
#else
    return false;
#endif
}

bool UPDGraphLibrary::BuildPatch(UObject* Asset, const FString& Text, int32 Nodes, int32 Edges)
{
#if ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION == 1
    if (!Asset || Nodes<1 || Edges<1) return false;
    const FString ClassName=Asset->GetClass()->GetName();
    if (ClassName!=TEXT("MetaSoundPatch") && ClassName!=TEXT("MetaSoundSource")) return false;
    FStructProperty* P=FindFProperty<FStructProperty>(Asset->GetClass(),TEXT("RootMetaSoundDocument"));
    if (!P || P->Struct!=FMetasoundFrontendDocument::StaticStruct()) return false;
    auto* Doc=P->ContainerPtrToValuePtr<FMetasoundFrontendDocument>(Asset);
    if (!Text.IsEmpty())
    {
        const TCHAR* End=P->ImportText_Direct(*Text,Doc,Asset,PPF_None);
        if (!End || *End) return false;
    }
    const auto& Data=Doc->RootGraph.Graph;
    if (Data.Nodes.Num()!=Nodes || Data.Edges.Num()!=Edges) return false;
    auto Runtime=Metasound::FFrontendGraphBuilder::CreateGraph(*Doc,TSet<FName>(),Asset->GetName());
    if (!Runtime.IsValid()) return false;
    if (!Text.IsEmpty()) Asset->MarkPackageDirty();
    auto* Base=Metasound::IMetasoundUObjectRegistry::Get().GetObjectAsAssetBase(Asset);
    if (!Base) return false;
    Base->RegisterGraphWithFrontend();
    return true;
#else
    return false;
#endif
}

bool UPDGraphLibrary::CompileEffect(UObject* Asset, int32 Count, bool Force)
{
#if ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION == 1
    auto* System=Cast<UNiagaraSystem>(Asset);
    if (!System || Count<1 || System->GetEmitterHandles().Num()!=Count) return false;
    System->RequestCompile(Force);
    System->WaitForCompilationComplete(false,false);
    return System->IsValid() && (FApp::CanEverRender() ? System->IsReadyToRun() : !Force);
#else
    return false;
#endif
}

UObject* UPDGraphLibrary::NewDataInstance(UBlueprint* Blueprint, const FString& Path)
{
#if ENGINE_MAJOR_VERSION == 5 && ENGINE_MINOR_VERSION == 1
    if (!Blueprint || Blueprint->ParentClass!=UPrimaryDataAsset::StaticClass() ||
        !Blueprint->GeneratedClass || Blueprint->GeneratedClass->HasAnyClassFlags(CLASS_Abstract) ||
        !Path.StartsWith(TEXT("/Game/")) || !FPackageName::IsValidLongPackageName(Path) ||
        FPackageName::DoesPackageExist(Path) || FindPackage(nullptr,*Path)) return nullptr;
    auto* Package=CreatePackage(*Path);
    auto* Result=NewObject<UPrimaryDataAsset>(Package, Blueprint->GeneratedClass,
        FName(*FPackageName::GetLongPackageAssetName(Path)), RF_Public|RF_Standalone|RF_Transactional);
    FAssetRegistryModule::AssetCreated(Result);
    Result->MarkPackageDirty();
    return Result;
#else
    return nullptr;
#endif
}
