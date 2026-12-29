from antlr4 import *
if "." in __name__:
    from .CresParser import CresParser
else:
    from CresParser import CresParser

# This class defines a complete listener for a parse tree produced by CresParser.
class CresListener(ParseTreeListener):

    # Enter a parse tree produced by CresParser#compilationUnit.
    def enterCompilationUnit(self, ctx:CresParser.CompilationUnitContext):
        pass

    # Exit a parse tree produced by CresParser#compilationUnit.
    def exitCompilationUnit(self, ctx:CresParser.CompilationUnitContext):
        pass


    # Enter a parse tree produced by CresParser#packageDecl.
    def enterPackageDecl(self, ctx:CresParser.PackageDeclContext):
        pass

    # Exit a parse tree produced by CresParser#packageDecl.
    def exitPackageDecl(self, ctx:CresParser.PackageDeclContext):
        pass


    # Enter a parse tree produced by CresParser#usingDecl.
    def enterUsingDecl(self, ctx:CresParser.UsingDeclContext):
        pass

    # Exit a parse tree produced by CresParser#usingDecl.
    def exitUsingDecl(self, ctx:CresParser.UsingDeclContext):
        pass


    # Enter a parse tree produced by CresParser#qualifiedName.
    def enterQualifiedName(self, ctx:CresParser.QualifiedNameContext):
        pass

    # Exit a parse tree produced by CresParser#qualifiedName.
    def exitQualifiedName(self, ctx:CresParser.QualifiedNameContext):
        pass


    # Enter a parse tree produced by CresParser#typeDecl.
    def enterTypeDecl(self, ctx:CresParser.TypeDeclContext):
        pass

    # Exit a parse tree produced by CresParser#typeDecl.
    def exitTypeDecl(self, ctx:CresParser.TypeDeclContext):
        pass


    # Enter a parse tree produced by CresParser#mainDecl.
    def enterMainDecl(self, ctx:CresParser.MainDeclContext):
        pass

    # Exit a parse tree produced by CresParser#mainDecl.
    def exitMainDecl(self, ctx:CresParser.MainDeclContext):
        pass


    # Enter a parse tree produced by CresParser#identifier.
    def enterIdentifier(self, ctx:CresParser.IdentifierContext):
        pass

    # Exit a parse tree produced by CresParser#identifier.
    def exitIdentifier(self, ctx:CresParser.IdentifierContext):
        pass


    # Enter a parse tree produced by CresParser#classDecl.
    def enterClassDecl(self, ctx:CresParser.ClassDeclContext):
        pass

    # Exit a parse tree produced by CresParser#classDecl.
    def exitClassDecl(self, ctx:CresParser.ClassDeclContext):
        pass


    # Enter a parse tree produced by CresParser#typeParams.
    def enterTypeParams(self, ctx:CresParser.TypeParamsContext):
        pass

    # Exit a parse tree produced by CresParser#typeParams.
    def exitTypeParams(self, ctx:CresParser.TypeParamsContext):
        pass


    # Enter a parse tree produced by CresParser#typeParam.
    def enterTypeParam(self, ctx:CresParser.TypeParamContext):
        pass

    # Exit a parse tree produced by CresParser#typeParam.
    def exitTypeParam(self, ctx:CresParser.TypeParamContext):
        pass


    # Enter a parse tree produced by CresParser#constraint.
    def enterConstraint(self, ctx:CresParser.ConstraintContext):
        pass

    # Exit a parse tree produced by CresParser#constraint.
    def exitConstraint(self, ctx:CresParser.ConstraintContext):
        pass


    # Enter a parse tree produced by CresParser#classMember.
    def enterClassMember(self, ctx:CresParser.ClassMemberContext):
        pass

    # Exit a parse tree produced by CresParser#classMember.
    def exitClassMember(self, ctx:CresParser.ClassMemberContext):
        pass


    # Enter a parse tree produced by CresParser#accessLabel.
    def enterAccessLabel(self, ctx:CresParser.AccessLabelContext):
        pass

    # Exit a parse tree produced by CresParser#accessLabel.
    def exitAccessLabel(self, ctx:CresParser.AccessLabelContext):
        pass


    # Enter a parse tree produced by CresParser#fieldDecl.
    def enterFieldDecl(self, ctx:CresParser.FieldDeclContext):
        pass

    # Exit a parse tree produced by CresParser#fieldDecl.
    def exitFieldDecl(self, ctx:CresParser.FieldDeclContext):
        pass


    # Enter a parse tree produced by CresParser#methodDecl.
    def enterMethodDecl(self, ctx:CresParser.MethodDeclContext):
        pass

    # Exit a parse tree produced by CresParser#methodDecl.
    def exitMethodDecl(self, ctx:CresParser.MethodDeclContext):
        pass


    # Enter a parse tree produced by CresParser#whereClause.
    def enterWhereClause(self, ctx:CresParser.WhereClauseContext):
        pass

    # Exit a parse tree produced by CresParser#whereClause.
    def exitWhereClause(self, ctx:CresParser.WhereClauseContext):
        pass


    # Enter a parse tree produced by CresParser#whereItem.
    def enterWhereItem(self, ctx:CresParser.WhereItemContext):
        pass

    # Exit a parse tree produced by CresParser#whereItem.
    def exitWhereItem(self, ctx:CresParser.WhereItemContext):
        pass


    # Enter a parse tree produced by CresParser#abstractMethodDecl.
    def enterAbstractMethodDecl(self, ctx:CresParser.AbstractMethodDeclContext):
        pass

    # Exit a parse tree produced by CresParser#abstractMethodDecl.
    def exitAbstractMethodDecl(self, ctx:CresParser.AbstractMethodDeclContext):
        pass


    # Enter a parse tree produced by CresParser#constructorDecl.
    def enterConstructorDecl(self, ctx:CresParser.ConstructorDeclContext):
        pass

    # Exit a parse tree produced by CresParser#constructorDecl.
    def exitConstructorDecl(self, ctx:CresParser.ConstructorDeclContext):
        pass


    # Enter a parse tree produced by CresParser#destructorDecl.
    def enterDestructorDecl(self, ctx:CresParser.DestructorDeclContext):
        pass

    # Exit a parse tree produced by CresParser#destructorDecl.
    def exitDestructorDecl(self, ctx:CresParser.DestructorDeclContext):
        pass


    # Enter a parse tree produced by CresParser#copyDecl.
    def enterCopyDecl(self, ctx:CresParser.CopyDeclContext):
        pass

    # Exit a parse tree produced by CresParser#copyDecl.
    def exitCopyDecl(self, ctx:CresParser.CopyDeclContext):
        pass


    # Enter a parse tree produced by CresParser#mixinImport.
    def enterMixinImport(self, ctx:CresParser.MixinImportContext):
        pass

    # Exit a parse tree produced by CresParser#mixinImport.
    def exitMixinImport(self, ctx:CresParser.MixinImportContext):
        pass


    # Enter a parse tree produced by CresParser#externSpec.
    def enterExternSpec(self, ctx:CresParser.ExternSpecContext):
        pass

    # Exit a parse tree produced by CresParser#externSpec.
    def exitExternSpec(self, ctx:CresParser.ExternSpecContext):
        pass


    # Enter a parse tree produced by CresParser#externClassDecl.
    def enterExternClassDecl(self, ctx:CresParser.ExternClassDeclContext):
        pass

    # Exit a parse tree produced by CresParser#externClassDecl.
    def exitExternClassDecl(self, ctx:CresParser.ExternClassDeclContext):
        pass


    # Enter a parse tree produced by CresParser#externMember.
    def enterExternMember(self, ctx:CresParser.ExternMemberContext):
        pass

    # Exit a parse tree produced by CresParser#externMember.
    def exitExternMember(self, ctx:CresParser.ExternMemberContext):
        pass


    # Enter a parse tree produced by CresParser#externMethodDecl.
    def enterExternMethodDecl(self, ctx:CresParser.ExternMethodDeclContext):
        pass

    # Exit a parse tree produced by CresParser#externMethodDecl.
    def exitExternMethodDecl(self, ctx:CresParser.ExternMethodDeclContext):
        pass


    # Enter a parse tree produced by CresParser#handleDecl.
    def enterHandleDecl(self, ctx:CresParser.HandleDeclContext):
        pass

    # Exit a parse tree produced by CresParser#handleDecl.
    def exitHandleDecl(self, ctx:CresParser.HandleDeclContext):
        pass


    # Enter a parse tree produced by CresParser#mixinDecl.
    def enterMixinDecl(self, ctx:CresParser.MixinDeclContext):
        pass

    # Exit a parse tree produced by CresParser#mixinDecl.
    def exitMixinDecl(self, ctx:CresParser.MixinDeclContext):
        pass


    # Enter a parse tree produced by CresParser#mixinMember.
    def enterMixinMember(self, ctx:CresParser.MixinMemberContext):
        pass

    # Exit a parse tree produced by CresParser#mixinMember.
    def exitMixinMember(self, ctx:CresParser.MixinMemberContext):
        pass


    # Enter a parse tree produced by CresParser#requirement.
    def enterRequirement(self, ctx:CresParser.RequirementContext):
        pass

    # Exit a parse tree produced by CresParser#requirement.
    def exitRequirement(self, ctx:CresParser.RequirementContext):
        pass


    # Enter a parse tree produced by CresParser#enumDecl.
    def enterEnumDecl(self, ctx:CresParser.EnumDeclContext):
        pass

    # Exit a parse tree produced by CresParser#enumDecl.
    def exitEnumDecl(self, ctx:CresParser.EnumDeclContext):
        pass


    # Enter a parse tree produced by CresParser#enumVariant.
    def enterEnumVariant(self, ctx:CresParser.EnumVariantContext):
        pass

    # Exit a parse tree produced by CresParser#enumVariant.
    def exitEnumVariant(self, ctx:CresParser.EnumVariantContext):
        pass


    # Enter a parse tree produced by CresParser#paramList.
    def enterParamList(self, ctx:CresParser.ParamListContext):
        pass

    # Exit a parse tree produced by CresParser#paramList.
    def exitParamList(self, ctx:CresParser.ParamListContext):
        pass


    # Enter a parse tree produced by CresParser#param.
    def enterParam(self, ctx:CresParser.ParamContext):
        pass

    # Exit a parse tree produced by CresParser#param.
    def exitParam(self, ctx:CresParser.ParamContext):
        pass


    # Enter a parse tree produced by CresParser#returnType.
    def enterReturnType(self, ctx:CresParser.ReturnTypeContext):
        pass

    # Exit a parse tree produced by CresParser#returnType.
    def exitReturnType(self, ctx:CresParser.ReturnTypeContext):
        pass


    # Enter a parse tree produced by CresParser#borrowType.
    def enterBorrowType(self, ctx:CresParser.BorrowTypeContext):
        pass

    # Exit a parse tree produced by CresParser#borrowType.
    def exitBorrowType(self, ctx:CresParser.BorrowTypeContext):
        pass


    # Enter a parse tree produced by CresParser#type.
    def enterType(self, ctx:CresParser.TypeContext):
        pass

    # Exit a parse tree produced by CresParser#type.
    def exitType(self, ctx:CresParser.TypeContext):
        pass


    # Enter a parse tree produced by CresParser#ownership.
    def enterOwnership(self, ctx:CresParser.OwnershipContext):
        pass

    # Exit a parse tree produced by CresParser#ownership.
    def exitOwnership(self, ctx:CresParser.OwnershipContext):
        pass


    # Enter a parse tree produced by CresParser#unownedType.
    def enterUnownedType(self, ctx:CresParser.UnownedTypeContext):
        pass

    # Exit a parse tree produced by CresParser#unownedType.
    def exitUnownedType(self, ctx:CresParser.UnownedTypeContext):
        pass


    # Enter a parse tree produced by CresParser#baseType.
    def enterBaseType(self, ctx:CresParser.BaseTypeContext):
        pass

    # Exit a parse tree produced by CresParser#baseType.
    def exitBaseType(self, ctx:CresParser.BaseTypeContext):
        pass


    # Enter a parse tree produced by CresParser#typeName.
    def enterTypeName(self, ctx:CresParser.TypeNameContext):
        pass

    # Exit a parse tree produced by CresParser#typeName.
    def exitTypeName(self, ctx:CresParser.TypeNameContext):
        pass


    # Enter a parse tree produced by CresParser#typeArgs.
    def enterTypeArgs(self, ctx:CresParser.TypeArgsContext):
        pass

    # Exit a parse tree produced by CresParser#typeArgs.
    def exitTypeArgs(self, ctx:CresParser.TypeArgsContext):
        pass


    # Enter a parse tree produced by CresParser#typeArg.
    def enterTypeArg(self, ctx:CresParser.TypeArgContext):
        pass

    # Exit a parse tree produced by CresParser#typeArg.
    def exitTypeArg(self, ctx:CresParser.TypeArgContext):
        pass


    # Enter a parse tree produced by CresParser#tupleType.
    def enterTupleType(self, ctx:CresParser.TupleTypeContext):
        pass

    # Exit a parse tree produced by CresParser#tupleType.
    def exitTupleType(self, ctx:CresParser.TupleTypeContext):
        pass


    # Enter a parse tree produced by CresParser#typeSuffix.
    def enterTypeSuffix(self, ctx:CresParser.TypeSuffixContext):
        pass

    # Exit a parse tree produced by CresParser#typeSuffix.
    def exitTypeSuffix(self, ctx:CresParser.TypeSuffixContext):
        pass


    # Enter a parse tree produced by CresParser#arraySuffix.
    def enterArraySuffix(self, ctx:CresParser.ArraySuffixContext):
        pass

    # Exit a parse tree produced by CresParser#arraySuffix.
    def exitArraySuffix(self, ctx:CresParser.ArraySuffixContext):
        pass


    # Enter a parse tree produced by CresParser#arraySize.
    def enterArraySize(self, ctx:CresParser.ArraySizeContext):
        pass

    # Exit a parse tree produced by CresParser#arraySize.
    def exitArraySize(self, ctx:CresParser.ArraySizeContext):
        pass


    # Enter a parse tree produced by CresParser#primitiveType.
    def enterPrimitiveType(self, ctx:CresParser.PrimitiveTypeContext):
        pass

    # Exit a parse tree produced by CresParser#primitiveType.
    def exitPrimitiveType(self, ctx:CresParser.PrimitiveTypeContext):
        pass


    # Enter a parse tree produced by CresParser#block.
    def enterBlock(self, ctx:CresParser.BlockContext):
        pass

    # Exit a parse tree produced by CresParser#block.
    def exitBlock(self, ctx:CresParser.BlockContext):
        pass


    # Enter a parse tree produced by CresParser#statement.
    def enterStatement(self, ctx:CresParser.StatementContext):
        pass

    # Exit a parse tree produced by CresParser#statement.
    def exitStatement(self, ctx:CresParser.StatementContext):
        pass


    # Enter a parse tree produced by CresParser#embeddedStmt.
    def enterEmbeddedStmt(self, ctx:CresParser.EmbeddedStmtContext):
        pass

    # Exit a parse tree produced by CresParser#embeddedStmt.
    def exitEmbeddedStmt(self, ctx:CresParser.EmbeddedStmtContext):
        pass


    # Enter a parse tree produced by CresParser#localVarDecl.
    def enterLocalVarDecl(self, ctx:CresParser.LocalVarDeclContext):
        pass

    # Exit a parse tree produced by CresParser#localVarDecl.
    def exitLocalVarDecl(self, ctx:CresParser.LocalVarDeclContext):
        pass


    # Enter a parse tree produced by CresParser#refDecl.
    def enterRefDecl(self, ctx:CresParser.RefDeclContext):
        pass

    # Exit a parse tree produced by CresParser#refDecl.
    def exitRefDecl(self, ctx:CresParser.RefDeclContext):
        pass


    # Enter a parse tree produced by CresParser#tupleDecl.
    def enterTupleDecl(self, ctx:CresParser.TupleDeclContext):
        pass

    # Exit a parse tree produced by CresParser#tupleDecl.
    def exitTupleDecl(self, ctx:CresParser.TupleDeclContext):
        pass


    # Enter a parse tree produced by CresParser#discardStmt.
    def enterDiscardStmt(self, ctx:CresParser.DiscardStmtContext):
        pass

    # Exit a parse tree produced by CresParser#discardStmt.
    def exitDiscardStmt(self, ctx:CresParser.DiscardStmtContext):
        pass


    # Enter a parse tree produced by CresParser#exprStatement.
    def enterExprStatement(self, ctx:CresParser.ExprStatementContext):
        pass

    # Exit a parse tree produced by CresParser#exprStatement.
    def exitExprStatement(self, ctx:CresParser.ExprStatementContext):
        pass


    # Enter a parse tree produced by CresParser#ifStmt.
    def enterIfStmt(self, ctx:CresParser.IfStmtContext):
        pass

    # Exit a parse tree produced by CresParser#ifStmt.
    def exitIfStmt(self, ctx:CresParser.IfStmtContext):
        pass


    # Enter a parse tree produced by CresParser#whileStmt.
    def enterWhileStmt(self, ctx:CresParser.WhileStmtContext):
        pass

    # Exit a parse tree produced by CresParser#whileStmt.
    def exitWhileStmt(self, ctx:CresParser.WhileStmtContext):
        pass


    # Enter a parse tree produced by CresParser#doWhileStmt.
    def enterDoWhileStmt(self, ctx:CresParser.DoWhileStmtContext):
        pass

    # Exit a parse tree produced by CresParser#doWhileStmt.
    def exitDoWhileStmt(self, ctx:CresParser.DoWhileStmtContext):
        pass


    # Enter a parse tree produced by CresParser#forStmt.
    def enterForStmt(self, ctx:CresParser.ForStmtContext):
        pass

    # Exit a parse tree produced by CresParser#forStmt.
    def exitForStmt(self, ctx:CresParser.ForStmtContext):
        pass


    # Enter a parse tree produced by CresParser#forInit.
    def enterForInit(self, ctx:CresParser.ForInitContext):
        pass

    # Exit a parse tree produced by CresParser#forInit.
    def exitForInit(self, ctx:CresParser.ForInitContext):
        pass


    # Enter a parse tree produced by CresParser#forUpdate.
    def enterForUpdate(self, ctx:CresParser.ForUpdateContext):
        pass

    # Exit a parse tree produced by CresParser#forUpdate.
    def exitForUpdate(self, ctx:CresParser.ForUpdateContext):
        pass


    # Enter a parse tree produced by CresParser#forEachStmt.
    def enterForEachStmt(self, ctx:CresParser.ForEachStmtContext):
        pass

    # Exit a parse tree produced by CresParser#forEachStmt.
    def exitForEachStmt(self, ctx:CresParser.ForEachStmtContext):
        pass


    # Enter a parse tree produced by CresParser#forPart.
    def enterForPart(self, ctx:CresParser.ForPartContext):
        pass

    # Exit a parse tree produced by CresParser#forPart.
    def exitForPart(self, ctx:CresParser.ForPartContext):
        pass


    # Enter a parse tree produced by CresParser#switchStmt.
    def enterSwitchStmt(self, ctx:CresParser.SwitchStmtContext):
        pass

    # Exit a parse tree produced by CresParser#switchStmt.
    def exitSwitchStmt(self, ctx:CresParser.SwitchStmtContext):
        pass


    # Enter a parse tree produced by CresParser#caseClause.
    def enterCaseClause(self, ctx:CresParser.CaseClauseContext):
        pass

    # Exit a parse tree produced by CresParser#caseClause.
    def exitCaseClause(self, ctx:CresParser.CaseClauseContext):
        pass


    # Enter a parse tree produced by CresParser#pattern.
    def enterPattern(self, ctx:CresParser.PatternContext):
        pass

    # Exit a parse tree produced by CresParser#pattern.
    def exitPattern(self, ctx:CresParser.PatternContext):
        pass


    # Enter a parse tree produced by CresParser#tryStmt.
    def enterTryStmt(self, ctx:CresParser.TryStmtContext):
        pass

    # Exit a parse tree produced by CresParser#tryStmt.
    def exitTryStmt(self, ctx:CresParser.TryStmtContext):
        pass


    # Enter a parse tree produced by CresParser#catchClause.
    def enterCatchClause(self, ctx:CresParser.CatchClauseContext):
        pass

    # Exit a parse tree produced by CresParser#catchClause.
    def exitCatchClause(self, ctx:CresParser.CatchClauseContext):
        pass


    # Enter a parse tree produced by CresParser#expression.
    def enterExpression(self, ctx:CresParser.ExpressionContext):
        pass

    # Exit a parse tree produced by CresParser#expression.
    def exitExpression(self, ctx:CresParser.ExpressionContext):
        pass


    # Enter a parse tree produced by CresParser#assignOp.
    def enterAssignOp(self, ctx:CresParser.AssignOpContext):
        pass

    # Exit a parse tree produced by CresParser#assignOp.
    def exitAssignOp(self, ctx:CresParser.AssignOpContext):
        pass


    # Enter a parse tree produced by CresParser#conditionalExpr.
    def enterConditionalExpr(self, ctx:CresParser.ConditionalExprContext):
        pass

    # Exit a parse tree produced by CresParser#conditionalExpr.
    def exitConditionalExpr(self, ctx:CresParser.ConditionalExprContext):
        pass


    # Enter a parse tree produced by CresParser#coalesceExpr.
    def enterCoalesceExpr(self, ctx:CresParser.CoalesceExprContext):
        pass

    # Exit a parse tree produced by CresParser#coalesceExpr.
    def exitCoalesceExpr(self, ctx:CresParser.CoalesceExprContext):
        pass


    # Enter a parse tree produced by CresParser#binaryExpr.
    def enterBinaryExpr(self, ctx:CresParser.BinaryExprContext):
        pass

    # Exit a parse tree produced by CresParser#binaryExpr.
    def exitBinaryExpr(self, ctx:CresParser.BinaryExprContext):
        pass


    # Enter a parse tree produced by CresParser#unaryExpr.
    def enterUnaryExpr(self, ctx:CresParser.UnaryExprContext):
        pass

    # Exit a parse tree produced by CresParser#unaryExpr.
    def exitUnaryExpr(self, ctx:CresParser.UnaryExprContext):
        pass


    # Enter a parse tree produced by CresParser#postfixExpr.
    def enterPostfixExpr(self, ctx:CresParser.PostfixExprContext):
        pass

    # Exit a parse tree produced by CresParser#postfixExpr.
    def exitPostfixExpr(self, ctx:CresParser.PostfixExprContext):
        pass


    # Enter a parse tree produced by CresParser#postfixOp.
    def enterPostfixOp(self, ctx:CresParser.PostfixOpContext):
        pass

    # Exit a parse tree produced by CresParser#postfixOp.
    def exitPostfixOp(self, ctx:CresParser.PostfixOpContext):
        pass


    # Enter a parse tree produced by CresParser#primary.
    def enterPrimary(self, ctx:CresParser.PrimaryContext):
        pass

    # Exit a parse tree produced by CresParser#primary.
    def exitPrimary(self, ctx:CresParser.PrimaryContext):
        pass


    # Enter a parse tree produced by CresParser#tupleExpr.
    def enterTupleExpr(self, ctx:CresParser.TupleExprContext):
        pass

    # Exit a parse tree produced by CresParser#tupleExpr.
    def exitTupleExpr(self, ctx:CresParser.TupleExprContext):
        pass


    # Enter a parse tree produced by CresParser#arrayLiteral.
    def enterArrayLiteral(self, ctx:CresParser.ArrayLiteralContext):
        pass

    # Exit a parse tree produced by CresParser#arrayLiteral.
    def exitArrayLiteral(self, ctx:CresParser.ArrayLiteralContext):
        pass


    # Enter a parse tree produced by CresParser#lambda.
    def enterLambda(self, ctx:CresParser.LambdaContext):
        pass

    # Exit a parse tree produced by CresParser#lambda.
    def exitLambda(self, ctx:CresParser.LambdaContext):
        pass


    # Enter a parse tree produced by CresParser#lambdaParamList.
    def enterLambdaParamList(self, ctx:CresParser.LambdaParamListContext):
        pass

    # Exit a parse tree produced by CresParser#lambdaParamList.
    def exitLambdaParamList(self, ctx:CresParser.LambdaParamListContext):
        pass


    # Enter a parse tree produced by CresParser#lambdaParam.
    def enterLambdaParam(self, ctx:CresParser.LambdaParamContext):
        pass

    # Exit a parse tree produced by CresParser#lambdaParam.
    def exitLambdaParam(self, ctx:CresParser.LambdaParamContext):
        pass


    # Enter a parse tree produced by CresParser#partsParam.
    def enterPartsParam(self, ctx:CresParser.PartsParamContext):
        pass

    # Exit a parse tree produced by CresParser#partsParam.
    def exitPartsParam(self, ctx:CresParser.PartsParamContext):
        pass


    # Enter a parse tree produced by CresParser#objectCreation.
    def enterObjectCreation(self, ctx:CresParser.ObjectCreationContext):
        pass

    # Exit a parse tree produced by CresParser#objectCreation.
    def exitObjectCreation(self, ctx:CresParser.ObjectCreationContext):
        pass


    # Enter a parse tree produced by CresParser#castExpr.
    def enterCastExpr(self, ctx:CresParser.CastExprContext):
        pass

    # Exit a parse tree produced by CresParser#castExpr.
    def exitCastExpr(self, ctx:CresParser.CastExprContext):
        pass


    # Enter a parse tree produced by CresParser#copyExpr.
    def enterCopyExpr(self, ctx:CresParser.CopyExprContext):
        pass

    # Exit a parse tree produced by CresParser#copyExpr.
    def exitCopyExpr(self, ctx:CresParser.CopyExprContext):
        pass


    # Enter a parse tree produced by CresParser#staticRef.
    def enterStaticRef(self, ctx:CresParser.StaticRefContext):
        pass

    # Exit a parse tree produced by CresParser#staticRef.
    def exitStaticRef(self, ctx:CresParser.StaticRefContext):
        pass


    # Enter a parse tree produced by CresParser#range.
    def enterRange(self, ctx:CresParser.RangeContext):
        pass

    # Exit a parse tree produced by CresParser#range.
    def exitRange(self, ctx:CresParser.RangeContext):
        pass


    # Enter a parse tree produced by CresParser#argList.
    def enterArgList(self, ctx:CresParser.ArgListContext):
        pass

    # Exit a parse tree produced by CresParser#argList.
    def exitArgList(self, ctx:CresParser.ArgListContext):
        pass


    # Enter a parse tree produced by CresParser#argument.
    def enterArgument(self, ctx:CresParser.ArgumentContext):
        pass

    # Exit a parse tree produced by CresParser#argument.
    def exitArgument(self, ctx:CresParser.ArgumentContext):
        pass


    # Enter a parse tree produced by CresParser#literal.
    def enterLiteral(self, ctx:CresParser.LiteralContext):
        pass

    # Exit a parse tree produced by CresParser#literal.
    def exitLiteral(self, ctx:CresParser.LiteralContext):
        pass


    # Enter a parse tree produced by CresParser#numberLiteral.
    def enterNumberLiteral(self, ctx:CresParser.NumberLiteralContext):
        pass

    # Exit a parse tree produced by CresParser#numberLiteral.
    def exitNumberLiteral(self, ctx:CresParser.NumberLiteralContext):
        pass


    # Enter a parse tree produced by CresParser#constLiteral.
    def enterConstLiteral(self, ctx:CresParser.ConstLiteralContext):
        pass

    # Exit a parse tree produced by CresParser#constLiteral.
    def exitConstLiteral(self, ctx:CresParser.ConstLiteralContext):
        pass


    # Enter a parse tree produced by CresParser#placeholder.
    def enterPlaceholder(self, ctx:CresParser.PlaceholderContext):
        pass

    # Exit a parse tree produced by CresParser#placeholder.
    def exitPlaceholder(self, ctx:CresParser.PlaceholderContext):
        pass



del CresParser