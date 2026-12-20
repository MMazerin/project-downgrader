#pragma once
#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "PDGraphLibrary.generated.h"

UCLASS()
class PDGRAPH_API UPDGraphLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static UObject* NewDataInstance(UBlueprint* Blueprint, const FString& Path);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static bool CompileEffect(UObject* Asset, int32 Count, bool Force);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static bool BuildPatch(UObject* Asset, const FString& Text, int32 Nodes, int32 Edges);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static bool FillCollection(UObject* Asset, UObject* Source, const FString& Prefix, const TArray<FString>& Entries);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static bool WaveSelector(UObject* Asset, const TArray<FString>& Paths, bool Verify);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static UObject* CreateControl(UBlueprint* Blueprint, UObject* Parent, const FString& Kind, const FString& Label);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static bool SetAssetField(UObject* Asset, bool Slot, const FString& Field, int32 Index, const FString& Value);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static bool RestoreCurve(UObject* Curve, const TArray<FString>& Lines);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static bool RestoreMembers(UBlueprint* Blueprint, const TArray<FString>& Variables, const TArray<FString>& Defaults);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static bool RestoreTimeline(UBlueprint* Blueprint, const FString& Label, const TArray<FString>& Lines, const TArray<FString>& Curves);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static bool RestoreType(UObject* Asset, const FString& Identity, const TArray<FString>& Entries, int32 NextId);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static bool SetShaderField(UObject* Target, bool EditorData, const FString& Field, int32 Index, const FString& Value);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static int32 SavedMinor(const FString& Filename);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static FString ReadGraph(UBlueprint* Blueprint, bool Construction);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static int32 WriteGraph(UBlueprint* Blueprint, bool Construction, const FString& Data);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static TArray<FString> DescribeActor(UBlueprint* Blueprint);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static bool RestoreActor(UBlueprint* Blueprint, const TArray<FString>& Fields);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static bool CompileChecked(UBlueprint* Blueprint);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static TArray<FString> ReadFunctions(UBlueprint* Blueprint);
    UFUNCTION(BlueprintCallable, Category="Downgrader")
    static bool WriteFunctions(UBlueprint* Blueprint, const TArray<FString>& Functions);
};
