package ovh.litapp.neurhome3.ui.categories

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.text.input.clearText
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.TextButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.launch
import ovh.litapp.neurhome3.application.AppViewModelFactory
import ovh.litapp.neurhome3.data.repositories.TagMoveDirection
import ovh.litapp.neurhome3.ui.INeurhomeViewModel
import ovh.litapp.neurhome3.ui.components.ApplicationsList
import ovh.litapp.neurhome3.ui.components.FitOrScrollLabel

const val UncategorizedScreenTestTag = "uncategorized-screen"
const val CategoryPagerTestTag = "category-pager"
const val TagNameInputTestTag = "tag-name-input"
const val CreateTagButtonTestTag = "create-tag-button"
const val RemoveTagButtonTestTag = "remove-tag-button"
const val ConfirmRemoveTagButtonTestTag = "confirm-remove-tag-button"
const val MoveTagLeftButtonTestTag = "move-tag-left-button"
const val MoveTagRightButtonTestTag = "move-tag-right-button"

@Composable
fun CategoryPager(
    viewModel: CategoryViewModel = viewModel(factory = AppViewModelFactory.Factory),
    includeHome: Boolean = true,
    homeContent: @Composable (onSwipeLeft: () -> Unit) -> Unit,
) {
    val tags by viewModel.tags.collectAsStateWithLifecycle()
    val pagerState = rememberPagerState(initialPage = 0) { tags.size + if (includeHome) 2 else 1 }
    val coroutineScope = rememberCoroutineScope()
    var previousTagCount by remember { mutableStateOf(tags.size) }
    val uncategorizedPage = tags.size + if (includeHome) 1 else 0
    val openUncategorized: () -> Unit = {
        coroutineScope.launch { pagerState.animateScrollToPage(uncategorizedPage) }
    }

    LaunchedEffect(tags.size) {
        val wasOnUncategorized = pagerState.currentPage == previousTagCount + if (includeHome) 1 else 0
        previousTagCount = tags.size
        if (wasOnUncategorized) pagerState.scrollToPage(uncategorizedPage)
        if (pagerState.currentPage > uncategorizedPage) pagerState.scrollToPage(uncategorizedPage)
    }
    BackHandler(enabled = includeHome && pagerState.currentPage == 0) { openUncategorized() }

    HorizontalPager(
        state = pagerState,
        modifier = Modifier.fillMaxSize().testTag(CategoryPagerTestTag),
    ) { page ->
        when {
            includeHome && page == 0 -> homeContent(openUncategorized)
            page < tags.size + if (includeHome) 1 else 0 -> {
                val tagIndex = page - if (includeHome) 1 else 0
                TagScreen(
                    name = tags[tagIndex].name,
                    viewModel = viewModel,
                    canMoveLeft = tagIndex > 0,
                    canMoveRight = tagIndex < tags.lastIndex,
                    onMoveLeft = { viewModel.moveTag(tags[tagIndex].name, TagMoveDirection.PREVIOUS) },
                    onMoveRight = { viewModel.moveTag(tags[tagIndex].name, TagMoveDirection.NEXT) },
                )
            }
            else -> UncategorizedScreen(onCreateTag = viewModel::createTag, viewModel = viewModel)
        }
    }
}

@Composable
fun TagScreen(
    name: String,
    viewModel: CategoryViewModel,
    modifier: Modifier = Modifier,
    canMoveLeft: Boolean = false,
    canMoveRight: Boolean = false,
    onMoveLeft: () -> Unit = {},
    onMoveRight: () -> Unit = {},
) {
    val applicationsFlow = remember(viewModel, name) { viewModel.applicationsForTag(name) }
    val applications by applicationsFlow.collectAsStateWithLifecycle(emptyList())
    val tags by viewModel.tags.collectAsStateWithLifecycle()
    val availableTags = remember(tags) { tags.map { it.name } }
    var showRemoveConfirmation by remember(name) { mutableStateOf(false) }
    Column(
        modifier = modifier.fillMaxSize(),
    ) {
        Box(
            modifier = Modifier.fillMaxWidth().padding(16.dp),
            contentAlignment = Alignment.Center,
        ) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                IconButton(
                    onClick = onMoveLeft,
                    enabled = canMoveLeft,
                    modifier = Modifier.testTag(MoveTagLeftButtonTestTag),
                ) {
                    Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Move $name left")
                }
                // The title is capped at whatever the three buttons leave instead of measuring at
                // its full intrinsic width. Without the weight a long tag name overflows the
                // header on a narrow screen (320dp is enough) and squeezes the last button - the
                // remove one - to a zero-width, untappable node: on such a device the tag could
                // not be removed at all. `fill = false` keeps the header centred on the width it
                // actually needs, which is how it already looked for a short name; inside that
                // width the label shrinks and then scrolls rather than ellipsizing, so a long tag
                // name is still readable in full.
                FitOrScrollLabel(
                    text = name,
                    style = MaterialTheme.typography.titleLarge,
                    modifier = Modifier.weight(1f, fill = false),
                )
                IconButton(
                    onClick = onMoveRight,
                    enabled = canMoveRight,
                    modifier = Modifier.testTag(MoveTagRightButtonTestTag),
                ) {
                    Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = "Move $name right")
                }
                IconButton(
                    onClick = { showRemoveConfirmation = true },
                    modifier = Modifier.testTag(RemoveTagButtonTestTag),
                ) {
                    Icon(Icons.Default.Delete, contentDescription = "Remove $name")
                }
            }
        }
        if (applications.isEmpty()) {
            Box(
                modifier = Modifier.fillMaxWidth().weight(1f).padding(16.dp),
                contentAlignment = Alignment.Center,
            ) {
                Text(text = "No applications in $name")
            }
        } else {
            ApplicationsList(
                list = applications,
                onLaunch = viewModel.appActions.launch,
                managementActions = viewModel.appActions.management,
                tagActions = viewModel.appActions.tags,
                availableTags = availableTags,
                modifier = Modifier.fillMaxWidth().weight(1f).padding(horizontal = 16.dp),
            )
        }
    }
    if (showRemoveConfirmation) {
        AlertDialog(
            onDismissRequest = { showRemoveConfirmation = false },
            title = { Text("Remove tag?") },
            text = { Text("Remove $name and all of its application assignments?") },
            confirmButton = {
                Button(
                    onClick = {
                        showRemoveConfirmation = false
                        viewModel.deleteTag(name)
                    },
                    modifier = Modifier.testTag(ConfirmRemoveTagButtonTestTag),
                ) { Text("Remove") }
            },
            dismissButton = {
                TextButton(onClick = { showRemoveConfirmation = false }) { Text("Cancel") }
            },
        )
    }
}

@Composable
fun UncategorizedScreen(
    modifier: Modifier = Modifier,
    onCreateTag: (String, (Boolean) -> Unit) -> Unit = { _, _ -> },
    viewModel: CategoryViewModel? = null,
) {
    val applicationsFlow = remember(viewModel) {
        viewModel?.applicationsForTag(null) ?: kotlinx.coroutines.flow.flowOf(emptyList())
    }
    val applications by applicationsFlow
        .collectAsStateWithLifecycle(emptyList())
    val nameState = rememberTextFieldState()
    var error by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(nameState) {
        snapshotFlow { nameState.text.toString() }
            .drop(1)
            .collect { error = null }
    }
    val contentModifier = modifier.fillMaxSize().padding(16.dp)
    val tagsFlow = remember(viewModel) {
        viewModel?.tags ?: kotlinx.coroutines.flow.flowOf(emptyList())
    }
    val tags by tagsFlow.collectAsStateWithLifecycle(emptyList())
    val availableTags = remember(tags) { tags.map { it.name } }
    val appActions = viewModel?.appActions ?: INeurhomeViewModel.AppActions()
    Column(
        modifier = contentModifier.testTag(UncategorizedScreenTestTag),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            OutlinedTextField(
                state = nameState,
                label = { Text("New tag") },
                isError = error != null,
                modifier = Modifier.weight(1f).testTag(TagNameInputTestTag),
            )
            IconButton(
                onClick = {
                    val name = nameState.text.toString()
                    if (name.isBlank()) error = "Tag name cannot be blank"
                    else onCreateTag(name) { created ->
                        error = if (created) null else "Tag already exists"
                        if (created) nameState.clearText()
                    }
                },
                modifier = Modifier.testTag(CreateTagButtonTestTag),
            ) {
                Icon(Icons.Default.Add, contentDescription = "Add tag")
            }
        }
        error?.let { Text(it) }
        if (applications.isEmpty()) {
            Text("No uncategorized applications", modifier = Modifier.padding(top = 12.dp))
        } else {
            ApplicationsList(
                list = applications,
                onLaunch = appActions.launch,
                managementActions = appActions.management,
                tagActions = appActions.tags,
                availableTags = availableTags,
                modifier = Modifier.fillMaxWidth().weight(1f),
            )
        }
    }
}
